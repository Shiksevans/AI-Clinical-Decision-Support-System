import {useEffect,useRef,useState} from "react"
import "./FamilyFollowups.css"

type Log={id:string;action:string;recorded_by:string;recorded_at:string;notes:string;due:string}
type Person={subject:string;label:string;discharge_id:string|null;status:string;version:number;due:string|null;initial:string|null;events:Log[]}
type View={people:Person[];as_of:string}
type Props={path:string;patient:string;episode:string;delivery:string;writable:boolean}
const statuses:Record<string,string>={upcoming:"Upcoming",overdue:"Overdue",unscheduled:"No date set",completed:"Completed",missed:"Missed",cancelled:"Cancelled",awaiting:"Awaiting discharge",unregistered:"Registration pending"}
const verbs:Record<string,string>={schedule:"Schedule",reschedule:"Reschedule",complete:"Record attendance",miss:"Mark missed",cancel:"Cancel appointment"}
const past:Record<string,string>={schedule:"Scheduled",reschedule:"Rescheduled",complete:"Attended",miss:"Missed",cancel:"Cancelled"}
const time=(v:string)=>new Date(v).toLocaleString("en-GB",{timeZone:"Africa/Nairobi",dateStyle:"medium",timeStyle:"short"})+" EAT"
const describe=(e:Log)=>[past[e.action],time(e.recorded_at),e.recorded_by,"Appointment "+time(e.due),e.notes].join(" · ")
function options(s:string){
  if(s==="overdue")return ["complete","miss","reschedule","cancel"]
  if(s==="upcoming")return ["complete","reschedule","cancel"]
  return ["schedule"]
}
function Editor({p,url,reload}:{p:Person;url:string;reload:()=>void}){
  const [action,choose]=useState("")
  const [error,fail]=useState("")
  const [busy,lock]=useState(false)
  const sending=useRef(false)
  const [pending,review]=useState<{key:string;body:string;summary:string}>()
  async function save(){
    if(!pending||sending.current)return
    sending.current=true
    lock(true)
    try{
      const res=await fetch(url,{method:"POST",redirect:"error",headers:{"Content-Type":"application/json","Idempotency-Key":pending.key},body:pending.body})
      const out=await res.json()
      if([422,409,404].includes(res.status)){
        fail(typeof out.detail==="string"?out.detail:"Check your date and text fields.")
        review(undefined)
        return
      }
      if(!res.ok||out.id!==pending.key||out.discharge_id!==p.discharge_id||out.subject!==p.subject||out.simulation_only!==true)throw Error()
      reload()
    }catch{fail("Save unconfirmed. Retry the same request or refresh before entering again.")}
    finally{sending.current=false;lock(false)}
  }
  return <>
    <label>Action for {p.label}<select disabled={busy||!!pending} value={action} onChange={e=>{choose(e.target.value);fail("")}}>
      <option value="">Choose action</option>{options(p.status).map(k=><option key={k} value={k}>{verbs[k]}</option>)}
    </select></label>
    {action&&<form key={action} onSubmit={e=>{
      e.preventDefault()
      if(busy||pending)return
      const fd=new FormData(e.currentTarget)
      const read=(k:string)=>String(fd.get(k)??"").trim()
      const due=read("due")?read("due")+"+03:00":null
      const notes=read("notes"),recorded_by=read("by")
      if(!notes||!recorded_by)return fail("Recorder and notes are required.")
      fail("")
      const body={action,due,notes,recorded_by,simulation_only:true,version:p.version,discharge_id:p.discharge_id,subject:p.subject}
      review({key:crypto.randomUUID(),body:JSON.stringify(body),summary:[p.label,verbs[action],due&&time(due),recorded_by,notes].filter(Boolean).join(" · ")})
    }}>
      <fieldset disabled={busy||!!pending}>
        {["schedule","reschedule"].includes(action)&&<label>New appointment (EAT)<input required name="due" type="datetime-local"/></label>}
        <label>Recorded by<input required name="by" maxLength={120}/></label>
        <label>{action==="complete"?"Visit notes":"Reason or plan"}<textarea required name="notes" maxLength={2000}/></label>
        <button type="submit">Review update</button>
      </fieldset>
    </form>}
    {pending&&<><p>{pending.summary}</p><button type="button" disabled={busy} onClick={()=>review(undefined)}>Edit</button>
      <button type="button" disabled={busy} onClick={save}>Confirm update</button></>}
    {error&&<p role="alert">{error}</p>}
  </>
}
export default function FamilyFollowups({path,patient,episode,delivery,writable}:Props){
  const url=path+"/followups"
  const [data,set]=useState<View>()
  const [version,bump]=useState(0)
  const [error,fail]=useState("")
  const [filter,select]=useState("")
  function reload(){select("");set(undefined);bump(v=>v+1)}
  useEffect(()=>{
    const ac=new AbortController()
    fail("")
    fetch(url,{signal:ac.signal,cache:"no-store",redirect:"error"}).then(async r=>{
      if(!r.ok)throw Error()
      const h=await r.json()
      if(h.patient_id!==patient||h.delivery_id!==delivery||h.pregnancy_id!==episode||h.simulation_only!==true||!Array.isArray(h.people))throw Error()
      if(!ac.signal.aborted)set(h)
    }).catch(()=>{if(!ac.signal.aborted)fail("Follow-ups unavailable. Refresh to reload.")})
    return ()=>ac.abort()
  },[patient,episode,delivery,url,version])
  const people=data?.people??[]
  const shown=people.filter(p=>!filter||p.status===filter)
  function print(p:Person){
    const win=window.open("","_blank")
    if(!win){fail("Allow pop-ups to preview the summary.");return}
    win.opener=null
    const doc=win.document
    doc.title="WardLight follow-up"
    function add(tag:string,text:string){
      const n=doc.createElement(tag);n.textContent=text;doc.body.append(n);return n
    }
    add("style","body{font:15px/1.6 system-ui;color:#16354c;max-width:700px;margin:auto;padding:24px;overflow-wrap:anywhere}p{break-inside:avoid;border-top:1px solid #acc;padding-top:10px}@media print{button{display:none}}")
    add("button","Print or save PDF").onclick=()=>win.print()
    add("h1",p.label+" · Follow-up summary")
    add("b","WARDLIGHT AI · SIMULATION ONLY")
    add("div","Delivery "+delivery)
    add("div","Discharge "+p.discharge_id)
    add("div","Snapshot "+time(data!.as_of))
    add("h2",statuses[p.status]+(p.due?" · "+time(p.due):""))
    add("p","Original follow-up · "+(p.initial?time(p.initial):"No date set"))
    p.events.forEach(e=>add("p",describe(e)))
    add("small","Local simulation record only. No external booking or notification.")
  }
  return <section className="family19">
    <div className="ppbar"><h4>Family follow-ups</h4><button type="button" onClick={reload}>Refresh follow-ups</button></div>
    <small>Simulation only · Local records for this delivery · No messages sent</small>
    {error&&<p role="alert">{error}</p>}
    {data&&<>
      <p>As of {time(data.as_of)} · Refresh after discharge changes</p>
      <div className="filters19">{["",...Object.keys(statuses).filter(k=>people.some(p=>p.status===k))].map(k=>
        <button key={k} type="button" aria-pressed={filter===k} onClick={()=>select(k)}>{statuses[k]??"All"} ({people.filter(p=>!k||p.status===k).length})</button>)}</div>
      <div className="grid19">{people.map(p=><article key={p.label} hidden={!shown.includes(p)} data-person={p.label}>
        <strong>{p.label}</strong> <span data-state={p.status}>{statuses[p.status]}</span>
        {p.due&&<p>{time(p.due)}</p>}
        {p.discharge_id&&<>
          <details><summary>Appointment history ({p.version})</summary>
            <p>Original follow-up · {p.initial?time(p.initial):"No date set"}</p>
            {p.events.slice().reverse().map(e=><p key={e.id}>{describe(e)}</p>)}
          </details>
          <button type="button" onClick={()=>print(p)}>Preview follow-up</button>
          {writable&&<Editor p={p} url={url} reload={reload}/>}
        </>}
      </article>)}</div>
    </>}
  </section>
}
