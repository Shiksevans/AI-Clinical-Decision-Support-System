import Prescriptions from "./Prescriptions"
import {useEffect,useRef,useState} from "react"
import "./Medication.css"
type Person={id:string;first_name:string;last_name:string;medical_record_number:string;bed:string|null;version:number;is_active:boolean}
type Row={patient_id:string;bed:string;movement:number;admission:number;version:number}
type EventRow={form?:string;issue?:{batch:string;issued:string;pharmacist:string}|null;patient_id:string;id:string;kind:string;bed:string;created:string;author:string;note:string;agent:string|null;dose_unit?:string;bd_second?:string;daily_first?:string;quantity:number|null;route:string|null;due:string|null;target:string|null;seq:number}
type Board={roster:Row[];items:EventRow[];unit:string}
const stamp=(t:string)=>new Date(t).toLocaleString("en-GB",{timeZone:"Africa/Nairobi",dateStyle:"medium",timeStyle:"short"})
const name=(p:Person)=>p.first_name+" "+p.last_name
const detail=(e:EventRow)=>e.kind==="order"?e.agent+" · "+(e.form||"Unspecified form")+" · "+e.quantity+" "+(e.dose_unit||"demo units")+" · "+e.route+" · "+stamp(e.due!):e.agent
function Log({items}:{items:EventRow[]}){
  return <div className="nlog">{!items.length?"No medication entries.":items.map(e=>{
    const prev=items.find(t=>t.id===e.target)
    return <article key={e.id}><b>#{e.seq} · {e.kind} {prev?"→ #"+prev.seq:""} {detail(e)}</b><small>{stamp(e.created)} EAT · {e.bed} · {e.author}</small><p>{e.note}</p>{e.issue&&<small>Dispensed by {e.issue.pharmacist} · {stamp(e.issue.issued)} EAT · Batch {e.issue.batch}</small>}</article>
  })}</div>
}
export function MedHistory({id}:{id:string}){
  const [items,set]=useState<EventRow[]>()
  const [error,fail]=useState(false)
  useEffect(()=>{
    const ac=new AbortController()
    fetch("/api/hospital/emar/history/"+id,{signal:ac.signal}).then(async r=>{
      const b=await r.json()
      if(!r.ok||!b.simulation_only||!b.items.every((e:EventRow)=>e.patient_id===id))throw Error()
      if(!ac.signal.aborted)set(b.items)
    }).catch(()=>{if(!ac.signal.aborted)fail(true)})
    return ()=>ac.abort()
  },[id])
  return <div className="medhistory"><h3>Medication history · all admissions</h3>{error?"History unavailable":items?<Log items={items}/>:"Loading…"}</div>
}
type Edit={row:Row;p:Person;kind:string;target?:EventRow;order?:EventRow}
function Editor({edit,close,done}:{edit:Edit;close:()=>void;done:()=>void}){
  const {row,p,kind,target,order}=edit
  const [pending,review]=useState<{body:string;key:string;summary:string}>()
  const [error,fail]=useState("")
  const [busy,set]=useState(false)
  const token=useRef<HTMLInputElement>(null)
  const sending=useRef(false)
  async function save(){
    if(!pending||sending.current)return
    sending.current=true;set(true)
    try{
      const r=await fetch("/api/hospital/emar",{method:"POST",headers:{"Content-Type":"application/json","X-Ward-Key":token.current?.value.trim()||"","Idempotency-Key":pending.key},body:pending.body})
      if(r.status===403){fail("Check the required training key.");return}
      if(r.status===409||r.status===422){fail("Check the scheduled time and latest chart. Close and refresh before retrying.");return}
      const receipt=await r.json()
      if(!r.ok||receipt.id!==pending.key||!receipt.simulation_only)throw Error()
      done()
    }catch{fail("Save unconfirmed. Retry this same request or refresh to verify.")}
    finally{sending.current=false;set(false)}
  }
  return <div className="wedit">
    <h3>{name(p)} · {p.medical_record_number} · {row.bed}</h3>
    <p>{order?detail(order):target?.agent} {target&&" · Previous entry #"+target.seq+" · "+target.kind}</p>
    <form onSubmit={e=>{
      e.preventDefault()
      if(pending||busy)return
      const fd=new FormData(e.currentTarget)
      const read=(k:string)=>String(fd.get(k)||"").trim()
      const action=read("result")||kind
      const data={patient_id:p.id,movement:row.movement,version:row.version,simulation_only:true,kind:action,author:"Training",note:read("note"),
        target:target?.id,agent:read("agent")||undefined,...(kind==="order"?{due:read("due")+":00+03:00",quantity:Number(read("quantity")),route:read("route")}:{})}
      fail("")
      review({body:JSON.stringify(data),key:crypto.randomUUID(),summary:[action,data.agent,data.quantity&&data.quantity+" demo units",data.route,data.due&&stamp(data.due)+" EAT",data.note,null].filter(Boolean).join(" · ")})
    }}>
      <fieldset disabled={!!pending||busy}>
        {kind==="order"&&<>
          <label>Fictional medication<select name="agent" required defaultValue=""><option value="">Choose</option>{["Demo A","Demo B","Demo C","Demo D"].map(x=><option key={x}>{x}</option>)}</select></label>
          <label>Demo units<input type="number" name="quantity" min="1" max="999" step="1" required/></label>
          <label>Simulated route<input required maxLength={50} name="route"/></label>
          <label>One scheduled time · EAT<input type="datetime-local" name="due" required/></label>
        </>}
        {kind==="allergy"&&<label>Synthetic allergen<input name="agent" required maxLength={80}/></label>}
        {kind==="result"&&<label>Recorded status<select required defaultValue="" name="result"><option value="">Select status</option>{(order?.issue?["given","withheld","refused","missed"]:["withheld","refused","missed"]).map(x=><option key={x}>{x}</option>)}</select></label>}

        <label>{kind==="allergy"?"Reported reaction":kind==="order"?"Order note":"Reason or correction note"}<textarea name="note" maxLength={1000} required/></label>
        <button className="wa">Review entry</button>
      </fieldset>
    </form>
    {pending&&<><p>{pending.summary}</p><label>{kind==="result"?"Nurse":"Nurse or doctor"} training key<input type="password" autoComplete="off" ref={token}/></label><button disabled={busy} onClick={()=>review(undefined)}>Edit</button><button className="wa" disabled={busy} onClick={save}>Confirm entry</button></>}
    <button disabled={busy} onClick={close}>Close</button>{error&&<p role="alert">{error}</p>}
  </div>
}
export default function Medication({unit,people,focus,refresh,nurseOnly=false,afterSave}:{nurseOnly?:boolean;afterSave?:()=>void;unit:string;people:Person[];focus:string;refresh:number}){
  const [b,set]=useState<Board>()
  const [error,fail]=useState(false)
  const [edit,change]=useState<Edit>()
  const [version,bump]=useState(0)
  const [now,tick]=useState(Date.now)
  const [notice,tell]=useState("")
  useEffect(()=>{
    const ac=new AbortController()
    const timer=setInterval(()=>tick(Date.now()),30000)
    fetch("/api/hospital/emar/ward/"+unit,{cache:"no-store",signal:ac.signal}).then(async r=>{
      const d=await r.json()
      if(!r.ok||!d.simulation_only||d.unit!==unit||!Array.isArray(d.roster)||!Array.isArray(d.items))throw Error()
      if(!ac.signal.aborted){set(d);fail(false);tick(Date.now())}
    }).catch(()=>{if(!ac.signal.aborted)fail(true)})
    return ()=>{clearInterval(timer);ac.abort()}
  },[unit,refresh,version])
  if(error)return <p role="alert">Medication chart unavailable. Reload station.</p>
  if(!b)return <p>Loading medication chart…</p>
  const person=(r:Row)=>people.find(p=>p.id===r.patient_id&&p.bed===r.bed&&p.version===r.movement)
  if(b.roster.length!==people.length||b.roster.some(r=>!person(r)))return <p role="alert">Ward changed. Refresh beds.</p>
  const rows=b.roster.filter(r=>!focus||focus===r.patient_id)
  const items=b.items.filter(e=>!focus||focus===e.patient_id)
  const next=new Map(items.filter(e=>e.target).map(e=>[e.target,e]))
  function last(e:EventRow){while(next.has(e.id))e=next.get(e.id)!;return e}
  const orders=items.filter(e=>e.kind==="order").sort((a,c)=>Date.parse(a.due!)-Date.parse(c.due!))
  const open=orders.filter(e=>!next.has(e.id))
  const allergies=items.filter(e=>e.kind==="allergy"&&!next.has(e.id))
  const overdue=(e:EventRow)=>Date.parse(e.due!)<now
  const patient=focus&&rows.length?person(rows[0]):undefined
  return <div className="med26">
    <h3>{patient?name(patient)+" · "+patient.medical_record_number:"Ward medication tasks"}</h3>
    <small>Simulation only · Training only · EAT · No allergy matching or dose checks. Times shown for status changes are recording times.</small>
    {notice&&<p role="status">{notice}</p>}
    {patient&&<><h4>Reported allergies</h4>{!allergies.length&&<p>None documented · allergy status unknown</p>}
      {allergies.map(a=><article key={a.id}><b>{a.agent}</b> · {a.note} · {a.author}
      {!edit&&<button disabled={!patient.is_active} onClick={()=>change({row:rows[0],p:patient,kind:"retract",target:a})}>Retract entry</button>}</article>)}</>}
    {edit?<Editor edit={edit} close={()=>change(undefined)} done={()=>{change(undefined);tell("Saved to simulation history");afterSave?.();set(undefined);bump(v=>v+1)}}/>:<>
      <div className="wbuttons">
        {patient&&<>
        <button disabled={!patient.is_active} onClick={()=>change({row:rows[0],p:patient,kind:"allergy"})}>Record allergy</button>
        <button onClick={()=>{document.body.classList.add("print26");try{window.print()}finally{document.body.classList.remove("print26")}}}>Print medication chart</button></>}
        <button onClick={()=>{set(undefined);bump(v=>v+1)}}>Refresh chart</button>
      </div>
      {patient&&!nurseOnly&&<Prescriptions key={patient.id} label={name(patient)+" · "+patient.medical_record_number+" · "+patient.bed} id={patient.id} enabled={patient.is_active} movement={rows[0].movement} version={rows[0].version} reload={()=>{set(undefined);tell("Prescription record saved");bump(v=>v+1)}}/>}
      <h4>{open.length} outstanding · {open.filter(overdue).length} overdue</h4>
      {!focus&&<p>Select a patient above to record an entry.</p>}
      {(focus?orders:open).map(o=>{
        const item=last(o)
        const row=rows.find(r=>r.patient_id===o.patient_id)!
        const p=person(row)!
        return <article key={o.id}><b>{row.bed} · {name(p)} · #{o.seq}</b><p>{detail(o)} EAT</p>
          {o.issue?<small>Dispensed · {o.issue.pharmacist} · Batch {o.issue.batch} · {stamp(o.issue.issued)} EAT</small>:o===item?<small>Awaiting pharmacy · Given unavailable</small>:null}
          <strong>{o===item?(overdue(o)?"Overdue":"Scheduled"):item.kind}</strong> · {item.note}
          {patient&&item.kind!=="collected"&&item.kind!=="cancelled"&&<button disabled={!p.is_active} onClick={()=>change({row,p,kind:"result",target:item,order:o})}>{item===o?(o.issue?"Record administration":"Record non-administration"):"Correct status"}</button>}</article>
      })}
      {patient&&<><h4>Current admission and allergy history</h4><Log items={items}/></>}
    </>}
  </div>
}
