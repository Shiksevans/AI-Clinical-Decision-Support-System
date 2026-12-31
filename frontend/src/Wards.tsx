import Nursing,{NursingHistory} from "./Nursing"
import {useEffect,useRef,useState} from "react"
import {BedDouble,ArrowLeft,ArrowRight,Hospital,Search} from "lucide-react"
import PatientProfile from "./PatientProfile"
import "./Wards.css"

type Bed={state:string;version:number;reason:string|null;recorder:string;changed:string;code:string;unit:string;label:string;department:string}
type Patient={date_of_birth:string;sex:string;id:string;first_name:string;last_name:string;medical_record_number:string;is_active:boolean;bed:string|null;admitted_at:string|null;alerts:number|null;version:number}
type Move={seq:number;origin:string|null;destination:string|null;recorded_by:string;reason:string;at_time:string;action:string}
type Census={activity:Record<string,Activity>;beds:Bed[];people:Patient[];today:Record<string,number>;simulation_only:boolean}
const name=(p:Patient)=>p.first_name+" "+p.last_name
const matches=(p:Patient,q:string)=>[name(p),p.medical_record_number,p.bed].join(" ").toLowerCase().includes(q.trim().toLowerCase())
const stamp=(s:string)=>new Date(s).toLocaleString("en-GB",{timeZone:"Africa/Nairobi",dateStyle:"medium",timeStyle:"short"})+" EAT"
const labels:Record<string,string>={admit:"Admit",transfer:"Transfer",discharge:"Discharge"}
type Activity=Record<string,number>
function demographics(p:Patient){
  const d=new Date(p.date_of_birth+"T00:00:00Z")
  const now=new Date(Date.now()+10800000)
  const days=Math.floor((now.getTime()-d.getTime())/86400000)
  const years=now.getUTCFullYear()-d.getUTCFullYear()-Number(now.toISOString().slice(5,10)<p.date_of_birth?.slice(5,10))
  const hours=Math.max(0,Math.floor((Date.now()-Date.parse(p.admitted_at||""))/3600000))
  return [p.sex,Number.isFinite(days)&&days>=0?(years>0?years+" yr":days+" days old"):"Age unknown",
    p.bed&&Number.isFinite(hours)?"Stay "+Math.floor(hours/24)+"d "+hours%24+"h":""].filter(Boolean).join(" · ")
}
function BedChange({bed,close,done}:{bed:Bed;close:()=>void;done:()=>void}){
  const [busy,set]=useState(false)
  const [msg,fail]=useState("")
  return <div className="wedit">
    <h3>{bed.label} · {bed.code} · {bed.state}</h3>
    {bed.reason&&<p>{bed.reason} · {bed.recorder} · {stamp(bed.changed)}</p>}
    <p>Reserved beds are held without a patient assignment. Release to available before admission.</p>
    <form onSubmit={async e=>{
      e.preventDefault()
      if(busy)return
      const f=new FormData(e.currentTarget)
      set(true)
      try{
        const response=await fetch("/api/hospital/beds/"+bed.code,{method:"POST",headers:{"Content-Type":"application/json"},
          body:JSON.stringify({version:bed.version,simulation_only:true,state:f.get("state"),reason:f.get("reason"),recorder:f.get("recorder")})})
        if(!response.ok)throw Error()
        done()
      }catch{fail("Change unconfirmed. Close, refresh and check the bed status.")}
      finally{set(false)}
    }}>
      <fieldset disabled={busy}>
        <label>New bed status<select required name="state" defaultValue=""><option value="">Choose status</option>
          {["available","cleaning","maintenance","reserved"].filter(s=>s!==bed.state).map(s=><option key={s}>{s}</option>)}</select></label>
        <label>Recorded by<input name="recorder" required maxLength={120}/></label>
        <label>Reason<input name="reason" required maxLength={500}/></label>
        <button className="wa" type="submit">Save bed status</button>
      </fieldset>
    </form>
    {msg&&<p role="alert">{msg}</p>}<button disabled={busy} onClick={close}>Close</button>
  </div>
}
function Handover({label,roster,beds}:{label:string;roster:Patient[];beds:Bed[]}){
  const [when,time]=useState("")
  return <><button disabled={!roster.length} onClick={()=>{
    time(stamp(new Date().toISOString()))
    setTimeout(()=>{document.body.classList.add("print24");try{window.print()}finally{document.body.classList.remove("print24")}},100)
  }}>Print ward handover</button>
  <div className="hand24">
    <h1>{label} · Shift handover</h1>
    <p>WardLight AI · Simulation only · {when}</p>
    <p>All {roster.length} patients in the last loaded ward snapshot · {beds.length} beds · {beds.filter(b=>b.state!=="available").length} blocked</p>
    {roster.map(p=><div key={p.id}><strong>{p.bed} · {name(p)} · {p.medical_record_number}</strong>
    <p>{demographics(p)} · Admitted {stamp(p.admitted_at!)} · Open alerts {p.alerts??"unknown"}</p>
    <p>Handover notes __________________________________________________</p></div>)}
    <p>Outgoing ____________________ Incoming ____________________</p>
  </div></>
}

function History({id}:{id:string}){
  const [rows,set]=useState<Move[]>()
  const [error,fail]=useState(false)
  useEffect(()=>{
    const ac=new AbortController()
    fetch("/api/hospital/movements/"+id,{signal:ac.signal,cache:"no-store"}).then(async r=>{
      if(!r.ok)throw Error()
      const h=await r.json()
      if(h.patient_id!==id||!h.simulation_only||!Array.isArray(h.items))throw Error()
      if(!ac.signal.aborted)set(h.items)
    }).catch(()=>{if(!ac.signal.aborted)fail(true)})
    return ()=>ac.abort()
  },[id])
  return <div className="whist">{error?"History unavailable":!rows?"Loading history…":!rows.length?"No ward movements yet.":rows.map(m=>
    <p key={m.seq}><b>{labels[m.action]} · {m.origin??"Outside"} → {m.destination??"Outside"}</b>
    <small>{stamp(m.at_time)} · {m.recorded_by}</small>{m.reason}</p>)}</div>
}

function Movement({p,action,data,unit,done,close}:{p:Patient;action:string;data:Census;unit:string;done:(s:string)=>void;close:()=>void}){
  const [target,pick]=useState(unit)
  const [pending,review]=useState<{body:string;key:string;summary:string}>()
  const [busy,lock]=useState(false)
  const sending=useRef(false)
  const [error,fail]=useState("")
  const occupied=new Set(data.people.map(x=>x.bed))
  const free=data.beds.filter(b=>b.unit===target&&b.state==="available"&&!occupied.has(b.code))
  async function save(){
    if(!pending||sending.current)return
    sending.current=true;lock(true)
    try{
      const r=await fetch("/api/hospital/movements",{method:"POST",redirect:"error",headers:{"Content-Type":"application/json","Idempotency-Key":pending.key},body:pending.body})
      const result=await r.json()
      if([404,409,422].includes(r.status)){
        fail(typeof result.detail==="string"?result.detail:"Check your entries.")
        review(undefined);return
      }
      if(!r.ok||result.id!==pending.key||result.patient_id!==p.id||result.simulation_only!==true)throw Error()
      done("Saved · "+pending.summary)
    }catch{fail("Save unconfirmed. Retry this same request or refresh before re-entering.")}
    finally{lock(false);sending.current=false}
  }
  return <div className="wedit">
    <h3>{labels[action]} · {name(p)}</h3>
    <small>{p.medical_record_number} · {p.bed??"No current bed"} · Simulation only</small>
    <form onSubmit={e=>{
      e.preventDefault()
      if(busy||pending)return
      const fd=new FormData(e.currentTarget)
      const read=(key:string)=>String(fd.get(key)??"").trim()
      const destination=read("bed")||null
      const reason=read("reason"),recorded_by=read("by")
      if(!reason||!recorded_by)return fail("Enter a recorder and reason.")
      const body={patient_id:p.id,origin:p.bed,destination,action,recorded_by,reason,version:p.version,simulation_only:true}
      fail("")
      review({key:crypto.randomUUID(),body:JSON.stringify(body),summary:[name(p),p.medical_record_number,labels[action],(p.bed??"Outside")+" → "+(destination??"Outside"),reason,recorded_by].join(" · ")})
    }}>
      <fieldset disabled={busy||!!pending}>
        {action!=="discharge"&&<>
          <label>Destination ward<select required value={target} onChange={e=>pick(e.target.value)}><option value="">Choose ward</option>
            {data.beds.filter((b,i,a)=>a.findIndex(x=>x.unit===b.unit)===i).map(b=><option key={b.unit} value={b.unit}>{b.label}</option>)}
          </select></label>
          <label>Available bed<select key={target} required name="bed" defaultValue=""><option value="">{target&&!free.length?"Ward full":"Choose bed"}</option>
            {free.map(b=><option key={b.code}>{b.code}</option>)}</select></label>
        </>}
        <label>Recorded by<input required maxLength={120} name="by"/></label>
        <label>Reason<input required maxLength={500} name="reason"/></label>
        <button type="submit" className="wa">Review movement</button>
      </fieldset>
    </form>
    {pending&&<><p>{pending.summary}</p><button disabled={busy} onClick={()=>review(undefined)}>Edit</button>
      <button disabled={busy} className="wa" onClick={save}>Confirm movement</button></>}
    <button disabled={busy} onClick={close}>Cancel</button>
    {error&&<p role="alert">{error}</p>}
  </div>
}

export default function Wards({admissions,refresh,registered=""}:{admissions:boolean;refresh:number;registered?:string}){
  const [data,set]=useState<Census>()
  const [version,bump]=useState(0)
  const [unit,choose]=useState("")
  const [dep,filter]=useState("")
  const [q,search]=useState(registered)
  const [station,openStation]=useState(false)
  const [bedEdit,manage]=useState<Bed>()
  const [page,go]=useState(0)
  const [list,show]=useState(admissions)
  const [status,scope]=useState("all")
  const [view,history]=useState("")
  const [edit,change]=useState<{p:Patient;action:string}>()
  const [error,fail]=useState("")
  const [notice,tell]=useState("")
  function load(){bump(v=>v+1);history("");go(0)}
  function navigate(code:string,directory:boolean){
    openStation(false);choose(code);show(directory);search("");go(0);history("");scope("all");tell("")
  }
  useEffect(()=>{
    const ac=new AbortController()
    fail("")
    fetch("/api/hospital/wards",{cache:"no-store",signal:ac.signal}).then(async r=>{
      if(!r.ok)throw Error()
      const s=await r.json()
      if(s.simulation_only!==true||!Array.isArray(s.people)||!Array.isArray(s.beds))throw Error()
      if(!ac.signal.aborted)set(s)
    }).catch(()=>{if(!ac.signal.aborted)fail("Ward data unavailable. Check the backend and database revision.")})
    return ()=>ac.abort()
  },[refresh,version])
  if(!data)return <div role="status">{error||"Loading beds and admissions…"}</div>
  const {beds,people,today}=data
  const units=beds.filter((b,i)=>beds.findIndex(x=>x.unit===b.unit)===i)
  const active=people.filter(p=>p.bed)
  const selected=units.find(b=>b.unit===unit)
  const here=beds.filter(b=>b.unit===unit)
  const inUnit=(p:Patient,code:string)=>p.bed?.startsWith(code+"-")
  const group=units.filter(b=>(!dep||dep===b.department)&&([b.label,b.unit,b.department].join(" ").toLowerCase().includes(q.toLowerCase().trim())||active.some(p=>inUnit(p,b.unit)&&matches(p,q))))
  const rows=people.filter(p=>matches(p,q)&&(list?(status==="all"||(status==="in"?!!p.bed:!p.bed&&p.is_active)):inUnit(p,unit)))
  if(!list)rows.sort((a,b)=>String(a.bed).localeCompare(String(b.bed)))
  const daily=data.activity?.[unit]||{}
  const blocked=beds.filter(b=>b.state!=="available").length
  const percent=beds.length?Math.round(100*active.length/beds.length):0
  return <div className="ward23">
    <div className="wsummary">{[["Admitted",active.length],["Available beds",beds.length-active.length-blocked],["Occupancy",percent+"%"],["Admissions",today.admit],["Transfers",today.transfer],["Discharges",today.discharge]].map(([k,v])=>
      <div key={k}><small>{k}</small><strong>{v}</strong></div>)}</div>
    <small>Simulation only · {blocked} beds on hold · Movement totals are for today in East Africa Time. Bed discharge is separate from clinical care plans.</small>
    {notice&&<p role="status">{notice}</p>}{error&&<p role="alert">{error}</p>}
    <div className="wbar">
      {(list||unit)&&!edit&&!bedEdit&&<button onClick={()=>{manage(undefined);change(undefined);navigate("",false)}}><ArrowLeft size={16}/> All units</button>}
      <h2>{list?"Admissions directory":selected?.label??"Departments"}</h2>
      {!list&&!edit&&!bedEdit&&<button className="wa" onClick={()=>{navigate(unit,true);scope("out")}}>Admit patient</button>}
      <button onClick={load}>Refresh beds</button>
    </div>
    {bedEdit&&<BedChange bed={bedEdit} close={()=>manage(undefined)} done={()=>{tell("Status updated · "+bedEdit.code);manage(undefined);load()}}/>}
    {edit&&<Movement key={edit.p.id+edit.action} {...edit} unit={unit} data={data} close={()=>change(undefined)} done={s=>{tell(s);change(undefined);load();if(list)scope("all")}}/>}
    {!edit&&!bedEdit&&<>
      {list&&registered&&q===registered&&<p>Registration saved. Select Admit to choose a ward and bed, or clear the search to return to all patients.</p>}
      {!list&&!unit&&<details className="compare24"><summary>Department occupancy · all units</summary>
        {[...new Set(beds.map(b=>b.department))].sort().map(d=>{
          const subset=beds.filter(b=>b.department===d)
          const used=subset.filter(b=>active.some(p=>p.bed===b.code)).length
          return <button key={d} onClick={()=>{filter(d);search("")}}><span>{d} · {used}/{subset.length}</span><progress value={used} max={subset.length}/><b>{Math.round(100*used/subset.length)}%</b></button>
        })}
      </details>}
      <div className="wbar">
        <label className="wfind"><Search size={16}/><input type="search" aria-label="Search wards or patients" placeholder={unit||list?"Name, MRN or bed":"Find a ward, unit or patient"} value={q} onChange={e=>{search(e.target.value);go(0)}}/></label>
        {list?<select aria-label="Admission status" value={status} onChange={e=>{scope(e.target.value);go(0)}}><option value="all">All patients</option><option value="in">Currently admitted</option><option value="out">Available for admission</option></select>:
          !unit&&<select aria-label="Department" value={dep} onChange={e=>filter(e.target.value)}><option value="">All departments</option>{[...new Set(units.map(b=>b.department))].sort().map(d=><option key={d}>{d}</option>)}</select>}
      </div>
      {!unit&&!list?<div className="wunits">
        {!group.length&&<p>No matching units.</p>}
        {group.map(b=>{
          const n=beds.filter(x=>x.unit===b.unit).length
          const held=beds.filter(x=>x.unit===b.unit&&x.state!=="available").length
          const occupants=active.filter(p=>inUnit(p,b.unit))
          const alerts=occupants.some(p=>p.alerts===null)?null:occupants.reduce((sum,p)=>sum+(p.alerts??0),0)
          return <button key={b.unit} data-unit={b.unit} onClick={()=>navigate(b.unit,false)}>
            <span className="wtop"><Hospital size={18}/>{b.department}<ArrowRight size={16}/></span>
            <b>{b.label}</b><span className="wtop"><BedDouble size={18}/>{occupants.length} of {n} occupied</span>
            <progress max={n} value={occupants.length} aria-label={b.label+" occupancy"}/>
            <span className="wtop">{n-occupants.length-held} free · {held} held <span>{alerts===null?"Alerts unavailable":alerts+" open alerts"}</span></span>
          </button>
        })}
      </div>:<>
        {!list&&selected&&<>
          <div className="wbar">
            <button className="wa" onClick={()=>openStation(!station)}>{station?"Hide nursing station":"Nursing station"}</button>
            <Handover label={selected.label} beds={here} roster={here.flatMap(b=>active.filter(p=>p.bed===b.code))}/>
            <small>Today · {daily.admit||0} admissions · {daily.incoming||0} transfers in · {daily.outgoing||0} out · {daily.internal||0} bed moves · {daily.discharge||0} discharges</small>
          </div>
          {station&&<Nursing key={unit} unit={unit} people={active.filter(p=>inUnit(p,unit))} refresh={refresh+version} reload={load}/>}
          <div className="map24">{here.map(b=>{
            const person=active.find(p=>p.bed===b.code)
            return person?<div key={b.code} data-state="occupied">
              <b>{b.code} · Occupied</b>
              <PatientProfile id={person.id} name={name(person)} reload={load}/>
              <small>{person.medical_record_number}</small>
              <button onClick={()=>{search(b.code);go(0)}}>Show actions</button>
            </div>:<button key={b.code} data-state={b.state} disabled={!!error} onClick={()=>manage(b)}>
            <b>{b.code} · {b.state}</b><small>Change status</small></button>
          })}</div>
        </>}
        <small>{rows.length} matching patients · Select a name to open the patient chart.</small>
        {rows.slice(page*12,page*12+12).map(p=><div key={p.id} className="wpatient">
          <div><PatientProfile id={p.id} name={name(p)} reload={load}/><small>{p.medical_record_number}</small><small>{demographics(p)}{!p.is_active&&" · Inactive"}</small></div>
          <div><b>{p.bed||"No bed"}</b><small>{p.admitted_at&&stamp(p.admitted_at)}{p.alerts!=null&&p.alerts>0&&" · "+p.alerts+" open alerts"}</small></div>
          <div className="wbuttons">
            {p.is_active&&<button disabled={!!error} onClick={()=>change({p,action:p.bed?"transfer":"admit"})}>{p.bed?"Transfer":"Admit"}</button>}
            {p.bed&&<button disabled={!!error} onClick={()=>change({p,action:"discharge"})}>Discharge</button>}
            <button onClick={()=>history(view===p.id?"":p.id)}>History</button>
          </div>
          {view===p.id&&<><History id={p.id}/><NursingHistory id={p.id}/></>}
        </div>)}
        {rows.length>12&&<div className="wbar"><button disabled={!page} onClick={()=>go(page-1)}>Previous</button>Page {page+1} of {Math.ceil(rows.length/12)}<button disabled={(page+1)*12>=rows.length} onClick={()=>go(page+1)}>Next</button></div>}
      </>}
    </>}
  </div>
}
