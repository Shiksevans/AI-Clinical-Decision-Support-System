import {useEffect,useState,useRef} from "react"

type Entry={id:string;seq:number;at_time:string;kind:string;notes:string;recorded_by:string;target:string|null;feeding:string|null;location:string|null;follow_up:string|null}
type History={child_id:string;outcome_id:string;simulation_only:boolean;items:Entry[];last:Entry|null;status:string;location:string|null;version:number}
const stamp=(s:string)=>new Date(s).toLocaleString("en-GB",{timeZone:"Africa/Nairobi"})+" EAT"
const now=()=>new Date(Date.now()+10800000).toISOString().slice(0,19)
const labels:Record<string,string>={admit:"Admission",care:"Care note",transfer:"Transfer",discharge:"Discharge",void:"Correct latest entry"}
function line(e:Entry){
  return ["#"+e.seq,labels[e.kind],stamp(e.at_time),e.recorded_by,e.location,e.notes,e.feeding&&"Feeding · "+e.feeding,e.follow_up&&"Follow-up · "+stamp(e.follow_up)].filter(Boolean).join(" · ")
}
export default function NeonatalCare({url,childId,outcomeId,writable}:{url:string;childId:string;outcomeId:string;writable:boolean}){
  const [data,set]=useState<History>()
  const [kind,choose]=useState("")
  const [version,refresh]=useState(0)
  const [error,fail]=useState("")
  const [pending,review]=useState<{key:string;body:string;summary:string}>()
  const [busy,lock]=useState(false)
  const saving=useRef(false)
  useEffect(()=>{
    const ac=new AbortController()
    set(undefined)
    fail("")
    fetch(url,{cache:"no-store",redirect:"error",signal:ac.signal}).then(async res=>{
      if(!res.ok)throw Error()
      const h:History=await res.json()
      if(h.child_id!==childId||h.outcome_id!==outcomeId||h.simulation_only!==true||h.items.length!==h.version)throw Error()
      if(!ac.signal.aborted)set(h)
    }).catch(()=>{if(!ac.signal.aborted)fail("Care history unavailable. Reload care.")})
    return ()=>ac.abort()
  },[url,childId,outcomeId,version])
  async function save(){
    if(!pending||saving.current||!writable)return
    saving.current=true
    lock(true)
    try{
      const res=await fetch(url,{method:"POST",redirect:"error",headers:{"Content-Type":"application/json","Idempotency-Key":pending.key},body:pending.body})
      if(res.status===409||res.status===422){
        const detail=(await res.json()).detail
        fail(typeof detail==="string"?detail:"Check the form fields.")
        review(undefined)
        return
      }
      if(!res.ok)throw Error()
      const receipt=await res.json()
      if(receipt.id!==pending.key||receipt.child_id!==childId||receipt.outcome_id!==outcomeId||receipt.simulation_only!==true)throw Error()
      review(undefined)
      choose("")
      refresh(n=>n+1)
    }catch{fail("Save unconfirmed. Retry this request or reload before re-entering.")}
    finally{saving.current=false;lock(false)}
  }
  const removed=new Set(data?.items.map(e=>e.target))
  function printSummary(){
    if(!data||data.status!=="discharged")return
    const w=window.open("","_blank")
    if(!w){fail("Allow pop-ups for discharge summaries.");return}
    w.opener=null
    const doc=w.document
    doc.title="WardLight discharge summary"
    function add(tag:string,text:string){
      const node=doc.createElement(tag)
      node.textContent=text
      doc.body.append(node)
      return node
    }
    add("style","body{font:15px/1.6 system-ui;color:#12334b;max-width:760px;margin:24px auto;padding:12px;overflow-wrap:anywhere}p{break-inside:avoid;border-top:1px solid #bad4db;padding:8px}button{padding:10px}@media print{button{display:none}}")
    add("button","Print or save PDF").onclick=()=>w.print()
    add("h1","Newborn discharge · SIMULATION ONLY")
    add("div","Newborn "+childId+" · Birth outcome "+outcomeId)
    add("div","Generated "+stamp(new Date().toISOString()))
    add("h2","Discharge plan")
    if(data.last)add("p",line(data.last))
    if(!data.last?.follow_up)add("div","No follow-up date recorded")
    add("h2","Prior care and transfers")
    for(const e of data.items)if(!removed.has(e.id)&&e.kind!=="void"&&e.kind!=="discharge")add("p",line(e))
    add("small","Simulation only · Follow-up dates do not create appointments.")
  }
  const options=data?.status==="unadmitted"?["admit"]:data?.status==="admitted"?["care","transfer","discharge","void"]:["void"]
  return <section className="care17">
    <h4>Care and discharge · EAT</h4>
    {error&&<p role="alert">{error}</p>}
    <button type="button" disabled={busy} onClick={()=>{review(undefined);choose("");refresh(n=>n+1)}}>Reload care</button>
    {data&&<>
      <p className="state17">{data.status==="unadmitted"?"No admission recorded":data.status==="admitted"?"Admitted":"Discharged"}{data.location&&" · "+data.location}</p>
      {data.status==="discharged"&&<>
        <p>{data.last?.follow_up?"Follow-up · "+stamp(data.last.follow_up):"No follow-up recorded"}</p>
        <button type="button" onClick={printSummary}>Preview discharge summary</button>
      </>}
      {writable&&<>
        <label>New care entry<select disabled={busy||!!pending} value={kind} onChange={e=>{choose(e.target.value);fail("")}}>
          <option value="">Choose action</option>{options.map(k=><option key={k} value={k}>{labels[k]}</option>)}
        </select></label>
        {kind&&<form key={kind} onSubmit={e=>{
          e.preventDefault()
          if(busy||pending)return
          const fd=new FormData(e.currentTarget)
          const get=(n:string)=>String(fd.get(n)??"").trim()
          const body={kind,expected_version:data.version,simulation_only:true,recorded_by:get("by"),notes:get("notes"),
            location:get("location")||null,feeding:get("feeding")||null,at_time:get("when")+"+03:00",
            follow_up:get("follow")?get("follow")+"+03:00":null,target:kind==="void"?data.last?.id:null}
          fail("")
          review({key:crypto.randomUUID(),body:JSON.stringify(body),summary:[labels[kind],body.recorded_by,body.at_time,body.location,body.notes,body.feeding,body.follow_up].filter(Boolean).join(" · ")})
        }}>
          <fieldset disabled={busy||!!pending}>
            {kind==="void"&&data.last&&<p>Mark this entry as entered in error. The original stays in history. {line(data.last)}</p>}
            <label>Recorded by<input name="by" required maxLength={120}/></label>
            <label>Event time (EAT)<input type="datetime-local" step="1" required name="when" defaultValue={now()}/></label>
            {["admit","transfer","discharge"].includes(kind)&&<label>{kind==="admit"?"Care location":"Destination"}<input name="location" required maxLength={160}/></label>}
            <label>{kind==="void"?"Correction reason":kind==="discharge"?"Discharge plan":"Care notes"}<textarea required name="notes" maxLength={2000}/></label>
            {kind!=="void"&&<label>Feeding notes<input name="feeding" maxLength={500}/></label>}
            {kind==="discharge"&&<label>Follow-up (EAT, optional, no booking)<input name="follow" type="datetime-local"/></label>}
            <button type="submit">Review care entry</button>
          </fieldset>
        </form>}
        {pending&&<><p>{pending.summary}</p><button type="button" disabled={busy} onClick={()=>review(undefined)}>Edit entry</button>
          <button type="button" disabled={busy} onClick={save}>Confirm care entry</button></>}
      </>}
      <details><summary>Care history ({data.version})</summary>
        {data.items.slice().reverse().map(e=><p key={e.id}>{removed.has(e.id)&&<b>Entered in error · </b>}{line(e)}
          {e.target&&" · Corrects #"+data.items.find(x=>x.id===e.target)?.seq}</p>)}
      </details>
    </>}
  </section>
}
