import Assessment,{WardPrint} from "./Assessment"
import Medication,{MedHistory} from "./Medication"
import {useEffect,useState,useRef} from "react"
import PatientProfile from "./PatientProfile"
import "./Nursing.css"

type Person={id:string;first_name:string;last_name:string;medical_record_number:string;bed:string|null;version:number;is_active:boolean}
type Row={patient_id:string;bed:string;movement:number;version:number}
type Entry=Row&{id:string;seq:number;kind:string;body:string;author:string;day:string;shift:string;created:string;due:string|null;target:string|null;background:string;assessment:string;recommendation:string}
type Board={unit:string;items:Entry[];roster:Row[];simulation_only:boolean}
const labels:Record<string,string>={assign:"Assign nurse",note:"Nursing note",observation:"Schedule observation",task:"Create task",sbar:"SBAR handover",complete:"Complete",cancel:"Cancel task"}
const eat=(t:string)=>new Date(t).toLocaleString("en-GB",{timeZone:"Africa/Nairobi",dateStyle:"medium",timeStyle:"short"})
const who=(p:Person)=>p.first_name+" "+p.last_name
function initial(){
  const d=new Date(Date.now()+10800000)
  const hour=d.getUTCHours()
  if(hour<7)d.setUTCDate(d.getUTCDate()-1)
  return {shift:hour<7||hour>=23?"Night":hour>=15?"Afternoon":"Morning",day:d.toISOString().slice(0,10)}
}
function EventLine({e,items}:{e:Entry;items:Entry[]}){
  const target=items.find(t=>t.id===e.target)
  return <article><strong>{labels[e.kind]} · {e.bed}</strong>
    <small>{eat(e.created)} EAT · {e.author} · {e.day} {e.shift}</small>
    {target&&<small>For {target.body}</small>}
    <p>{e.kind==="sbar"?"Situation · ":""}{e.body}</p>
    {e.kind==="sbar"&&<><p>Background · {e.background}</p><p>Assessment · {e.assessment}</p><p>Recommendation · {e.recommendation}</p></>}
    {e.due&&<small>Due {eat(e.due)} EAT</small>}</article>
}
export function NursingHistory({id}:{id:string}){
  const [rows,set]=useState<Entry[]>()
  const [failed,fail]=useState(false)
  useEffect(()=>{
    const ac=new AbortController()
    fetch("/api/hospital/nursing/"+id,{signal:ac.signal}).then(async r=>{
      const d=await r.json()
      if(!r.ok||!d.simulation_only||!d.items.every((e:Entry)=>e.patient_id===id))throw Error()
      if(!ac.signal.aborted)set(d.items)
    }).catch(()=>{if(!ac.signal.aborted)fail(true)})
    return ()=>ac.abort()
  },[id])
  return <><MedHistory id={id}/><div className="nlog"><h3>Nursing history · all admissions</h3>{failed?"History unavailable":!rows?"Loading…":rows.length?rows.map(e=><EventLine key={e.id} e={e} items={rows}/>):"No nursing entries yet."}</div></>
}
function Editor({row,p,shift,day,kind,target,close,saved}:{row:Row;p:Person;shift:string;day:string;kind:string;target?:Entry;close:()=>void;saved:()=>void}){
  const [busy,set]=useState(false)
  const [msg,fail]=useState("")
  const pending=useRef<{body:string;key:string}|null>(null)
  const sending=useRef(false)
  return <div className="wedit">
    <h3>{labels[kind]} · {who(p)} · {row.bed}</h3>
    <small>{p.medical_record_number} · {day} · {shift} · EAT</small>
    {target&&<p>{target.body} · {target.due&&eat(target.due)}</p>}
    <form onSubmit={async e=>{
      e.preventDefault()
      if(sending.current)return
      const fd=new FormData(e.currentTarget)
      const read=(n:string)=>String(fd.get(n)||"").trim()
      const body=JSON.stringify({kind,shift,day,patient_id:p.id,movement:row.movement,version:row.version,simulation_only:true,
        author:read("author"),body:read("body"),target:target?.id,due:read("due")?read("due")+":00+03:00":undefined,
        ...(kind==="sbar"?{background:read("background"),assessment:read("assessment"),recommendation:read("recommendation")}:{})})
      if(!pending.current||pending.current.body!==body)pending.current={body,key:crypto.randomUUID()}
      const {key}=pending.current
      sending.current=true;set(true)
      try{
        const r=await fetch("/api/hospital/nursing",{method:"POST",headers:{"Content-Type":"application/json","Idempotency-Key":key},body})
        if(r.status===409){fail("Record changed. Close and refresh before entering again.");return}
        if(r.status===422){fail("Check required text and date fields.");return}
        if(!r.ok||(await r.json()).id!==key)throw Error()
        saved()
      }catch{fail("Save unconfirmed. Retry without changing the form or refresh to verify.")}
      finally{sending.current=false;set(false)}
    }}>
      <fieldset disabled={busy}>
        <label>Recorded by<input name="author" required maxLength={100}/></label>
        <label>{kind==="sbar"?"Situation":kind==="assign"?"Nurse name":kind==="cancel"?"Cancellation reason":kind==="complete"?"Completion note":"Details"}<textarea required name="body" maxLength={kind==="assign"?100:2000}/></label>
        {kind==="sbar"&&["Background","Assessment","Recommendation"].map(k=><label key={k}>{k}<textarea name={k.toLowerCase()} required maxLength={2000}/></label>)}
        {["task","observation"].includes(kind)&&<label>Due in Nairobi time<input type="datetime-local" name="due" required/></label>}
        <button className="wa" type="submit">Save entry</button>
      </fieldset>
    </form>
    {msg&&<p role="alert">{msg}</p>}<button disabled={busy} onClick={close}>Close</button>
  </div>
}
export default function Nursing({unit,people,refresh,reload}:{unit:string;people:Person[];refresh:number;reload:()=>void}){
  const [meds,openMeds]=useState(false)
  const [board,set]=useState<Board>()
  const [error,fail]=useState("")
  const [period,periodSet]=useState(initial)
  const {day,shift}=period
  const [focus,choose]=useState("")
  const [editing,edit]=useState<{row:Row;p:Person;kind:string;target?:Entry}>()
  const [clock,tick]=useState(Date.now)
  const [version,bump]=useState(0)
  const [filter,show]=useState("All")
  const [notice,tell]=useState("")
  useEffect(()=>{const t=setInterval(()=>tick(Date.now()),30000);return ()=>clearInterval(t)},[])
  useEffect(()=>{
    const ac=new AbortController()
    fetch("/api/hospital/station/"+unit,{signal:ac.signal,cache:"no-store"}).then(async r=>{
      const b=await r.json()
      if(!r.ok||!b.simulation_only||b.unit!==unit||!Array.isArray(b.items)||!Array.isArray(b.roster))throw Error()
      if(!ac.signal.aborted){set(b);fail("");tick(Date.now())}
    }).catch(()=>{if(!ac.signal.aborted)fail("Station unavailable. Refresh beds to retry.")})
    return ()=>ac.abort()
  },[unit,refresh,version])
  if(!board)return <p>{error||"Loading nursing station…"}</p>
  const {roster,items}=board
  const person=(row:Row)=>people.find(p=>p.id===row.patient_id&&p.version===row.movement&&p.bed===row.bed)
  const stale=roster.some(r=>!person(r))||roster.length!==people.length
  const chosen=roster.find(r=>r.patient_id===focus)
  const active=chosen?person(chosen):undefined
  const scoped=items.filter(e=>!focus||e.patient_id===focus)
  const finished=new Map(items.filter(e=>e.target).map(e=>[e.target,e.kind]))
  const tasks=scoped.filter(e=>e.due).sort((a,b)=>Date.parse(a.due!)-Date.parse(b.due!))
  const status=(e:Entry)=>finished.get(e.id)==="complete"?"Completed":finished.has(e.id)?"Cancelled":Date.parse(e.due!)<clock?"Overdue":"Pending"
  const states=["All","Pending","Overdue","Completed","Cancelled"]
  return <section className="n25">
    <h2>Nursing station · {unit}</h2>
    <small>Simulation only · Nairobi shifts start at 07:00, 15:00 and 23:00. Use the start date for night duty. Task times are independent of the selected shift.</small>
    {notice&&<p role="status">{notice}</p>}
    {(stale||error)&&<p role="alert">{error||"Ward roster changed. Refresh beds."}</p>}
    {editing?<Editor {...editing} day={day} shift={shift} close={()=>edit(undefined)} saved={()=>{edit(undefined);tell("Saved · "+labels[editing.kind]);bump(v=>v+1)}}/>:!stale&&!error&&<>
      <div className="wbar">
        <input aria-label="Shift date" type="date" value={day} onChange={e=>periodSet({day:e.target.value,shift})}/>
        <select aria-label="Nursing shift" value={shift} onChange={e=>periodSet({day,shift:e.target.value})}>{["Morning","Afternoon","Night"].map(x=><option key={x}>{x}</option>)}</select>
        <button onClick={()=>periodSet(initial())}>Current shift</button>
        <button onClick={()=>{choose("");tell("")}}>Whole ward</button>
        <button onClick={reload}>Reload station</button>
      </div>
      <div className="npeople">{roster.map(r=>{
        const assignment=items.find(e=>e.kind==="assign"&&e.patient_id===r.patient_id&&e.movement===r.movement&&e.day===day&&e.shift===shift)
        return <button key={r.patient_id} aria-pressed={focus===r.patient_id} onClick={()=>{choose(r.patient_id);tell("")}}><b>{r.bed} · {who(person(r)!)}</b><small>{assignment?"Nurse · "+assignment.body:"Unassigned"}</small></button>
      })}</div>
      {!focus&&roster.length>0&&<WardPrint rows={roster} day={day} shift={shift}/>}
      {active&&chosen&&<Assessment key={focus+":"+chosen.movement+day+shift} id={focus} movement={chosen.movement} day={day} shift={shift}/>}
      {!roster.length&&<p>No patients admitted to this ward.</p>}
      {active&&chosen&&<><PatientProfile id={active.id} name={who(active)} reload={reload}/><small>{active.medical_record_number} · {active.bed}</small>
        <div className="wbuttons">{["assign","note","task","observation","sbar"].map(k=><button key={k} disabled={!day||!active.is_active} onClick={()=>edit({row:chosen,p:active,kind:k})}>{labels[k]}</button>)}</div></>}
      <div className="wbuttons"><button className="wa" aria-expanded={meds} onClick={()=>openMeds(!meds)}>{meds?"Hide medication chart":"Medication chart"}</button></div>
      {meds&&<Medication key={unit+focus} unit={unit} people={people} focus={focus} refresh={refresh}/>}
      <h3>{active?who(active):"Ward"} · Tasks and observations</h3>
      <div className="wbuttons">{states.map(s=><button key={s} aria-pressed={filter===s} onClick={()=>show(s)}>{s} ({tasks.filter(e=>s==="All"||status(e)===s).length})</button>)}</div>
      <small>Completion records a task update only. Enter measurement values in the patient chart.</small>
      <div className="nlog">{tasks.filter(e=>filter==="All"||status(e)===filter).map(e=>{
        const row=roster.find(r=>r.patient_id===e.patient_id)!
        const p=person(row)!
        return <article key={e.id}><strong data-status={status(e)}>{status(e)} · {e.kind} · {row.bed} · {who(p)}</strong><p>{e.body}</p><small>Due {eat(e.due!)} EAT</small>
        {!finished.has(e.id)&&<div className="wbuttons">{["complete","cancel"].map(k=><button key={k} disabled={!day||!p.is_active} onClick={()=>edit({row,p,kind:k,target:e})}>{labels[k]}</button>)}</div>}</article>
      })}</div>
      <h3>Activity timeline · current admissions</h3>
      <div className="nlog">{!scoped.length?"No entries yet. Select a patient to begin.":scoped.map(e=><div key={e.id}><b>{who(person(roster.find(r=>r.patient_id===e.patient_id)!)!)}</b><EventLine e={e} items={items}/></div>)}</div>
    </>}
  </section>
}
