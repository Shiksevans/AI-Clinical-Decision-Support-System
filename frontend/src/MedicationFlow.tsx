import Operations48,{Batch48} from "./Operations48"
import {useEffect,useRef,useState} from "react"
import Medication from "./Medication"
import Prescriptions from "./Prescriptions"
import "./MedicationFlow.css"
type P={id:string;bed:string;version:number;first_name:string;last_name:string;medical_record_number:string;is_active:boolean;chart_version:number;unit:string;label:string}
type Slot={patient_id:string;agent:string;dose_unit?:string;bd_second?:string;daily_first?:string;quantity:number;route:string;form?:string;duration?:number;hours?:number;count?:number;due:string;id:string;seq:number;author:string;note:string;issue:null|{batch:string;issued:string;pharmacist:string}}
type Snapshot={units:{unit:string;label:string;outpatient:boolean}[];people:P[];orders:Slot[];allergies:Slot[]}
const who=(p:P)=>p.first_name+" "+p.last_name
const when=(d:string)=>new Date(d).toLocaleString("en-GB",{timeZone:"Africa/Nairobi",dateStyle:"medium",timeStyle:"short"})+" EAT"
function Issue({slot,p,finish,close}:{slot:Slot;p:P;finish:()=>void;close:()=>void}){
  const [busy,set]=useState(false),[error,fail]=useState("")
  const previous=useRef<{key:string;body:string}|null>(null)
  const sending=useRef(false)
  return <form className="wedit" onSubmit={async e=>{
    e.preventDefault()
    if(sending.current)return
    const data=new FormData(e.currentTarget)
    const body=JSON.stringify({patient_id:p.id,movement:p.version,slot:slot.id,batch:String(data.get("batch")).trim(),simulation_only:true})
    if(previous.current?.body!==body)previous.current={body,key:crypto.randomUUID()}
    const key=previous.current.key
    sending.current=true;set(true)
    try{
      const r=await fetch("/api/hospital/pharmacy",{method:"POST",headers:{"Content-Type":"application/json","X-Ward-Key":String(data.get("key")).trim(),"Idempotency-Key":key},body})
      const reply=await r.json()
      if(!r.ok){fail(typeof reply.detail==="string"?reply.detail:"Check the batch and role.");return}
      if(reply.id!==key||reply.slot!==slot.id||!reply.simulation_only)throw Error()
      window.dispatchEvent(new Event("stock50"));finish()
    }catch{fail("Issue unconfirmed. Retry unchanged or refresh to verify.")}
    finally{sending.current=false;set(false)}
  }}>
    <fieldset disabled={busy}>
      <Batch48 slot={slot}/>
      <label>Pharmacist training key<input name="key" type="password" required autoComplete="off"/></label>
      <label><span><input type="checkbox" required/> I checked the synthetic patient, order and quantity.</span></label>
      <button className="wa" type="submit">Confirm dispensing</button>
      <button type="button" onClick={close}>Cancel</button>
    </fieldset>
    {error&&<p role="alert">{error}</p>}
  </form>
}
export default function MedicationFlow({refresh}:{refresh:number}){
  const [snap,set]=useState<Snapshot>(),[error,fail]=useState(false),[version,bump]=useState(0)
  const [mode,view]=useState("Doctor"),[id,choose]=useState(""),[q,search]=useState(""),[unit,filter]=useState("")
  const [slot,open]=useState(""),[notice,tell]=useState(""),[tab,status]=useState("Awaiting pharmacy")
  const reload=()=>{bump(v=>v+1);open("")}
  useEffect(()=>{
    const ac=new AbortController()
    fetch("/api/hospital/pharmacy",{cache:"no-store",signal:ac.signal}).then(async r=>{
      const data=await r.json()
      if(!r.ok||!Array.isArray(data.units)||!data.simulation_only||!Array.isArray(data.people)||!Array.isArray(data.orders))throw Error()
      if(!ac.signal.aborted){set(data);fail(false)}
    }).catch(()=>{if(!ac.signal.aborted)fail(true)})
    return ()=>ac.abort()
  },[refresh,version])
  if(error)return <p role="alert">Medication workspace unavailable. <button onClick={reload}>Retry</button></p>
  if(!snap)return <p>Loading current admissions…</p>
  const {people,orders,allergies}=snap
  const selected=people.find(p=>p.id===id)
  const matches=people.filter(p=>(!unit||p.unit===unit)&&[who(p),p.medical_record_number,p.bed].join(" ").toLowerCase().includes(q.trim().toLowerCase()))
  const pending=orders.filter(o=>!o.issue).length
  const alerts=(p:P)=>allergies.filter(a=>a.patient_id===p.id).map(a=>a.agent+" · "+a.note).join(" / ")||"None recorded · status unknown"
  const pharmacy=mode==="Pharmacy"
  const list=orders.filter(o=>matches.some(p=>p.id===o.patient_id)&&!!o.issue===(tab==="Dispensed"))
  return <div className="ward23 flow26">
    <small>Simulation only · Admissions and outpatient visits · Training catalogue only · No dose, allergy or interaction checks.</small>
    <div className="wbar">{["Doctor","Pharmacy","Nurse"].map((t,i)=><button key={t} className={t===mode?"wa":""} aria-pressed={t===mode} onClick={()=>{view(t);open("");tell("");search("");filter("");status("Awaiting pharmacy")}}>{i+1}. {t} · {["Prescribe","Dispense","Administer"][i]}</button>)}
      <button onClick={reload}>Refresh queue</button></div>
    {pharmacy&&<Operations48 epoch={version}/>}
    <p>{pending} awaiting pharmacy · {orders.length-pending} dispensed and awaiting an outcome</p>
    {notice&&<p role="status">{notice}</p>}
    <div className="wbar">
      <select aria-label="Ward" value={unit} onChange={e=>{filter(e.target.value);choose("");open("")}}><option value="">All wards & units</option>
      {snap.units.map(({unit:u,label:l})=><option key={u} value={u}>{l} ({people.filter(p=>p.unit===u).length})</option>)}</select>
      <input aria-label="Find patient" placeholder="Name, MRN or bed" value={q} onChange={e=>{search(e.target.value);choose("");open("")}}/>
      {pharmacy?<select aria-label="Pharmacy queue" value={tab} onChange={e=>{status(e.target.value);open("")}}><option>Awaiting pharmacy</option><option>Dispensed</option></select>:
      <select aria-label="Select admitted patient" value={id} onChange={e=>{choose(e.target.value);tell("")}}><option value="">Select patient</option>
        {matches.map(p=><option key={p.id} value={p.id}>{p.bed} · {who(p)} · {p.medical_record_number}</option>)}</select>}
    </div>
    {unit&&!people.some(p=>p.unit===unit)?<p role="status">No patients currently registered in this unit.</p>:pharmacy?<><h2>{tab} · {list.length}</h2>
      {!list.length&&<p>No matching doses. A doctor can create an order under Prescribe.</p>}
      {list.map(o=>{
        const p=people.find(p=>p.id===o.patient_id)!
        return <article key={o.id} className="dose26">
          <b>{p.bed} · {who(p)} · {p.medical_record_number}</b><small>Order #{o.seq} · {o.author} · Due {when(o.due)}</small>
          <h3>{o.agent} · {o.form||"Form unspecified"} · {o.quantity} {o.dose_unit||"demo units"} · {o.route}</h3>
          <p>{o.bd_second?"BD · twice daily at "+o.daily_first+" and "+o.bd_second+" EAT":o.hours?"Every "+o.hours+" h":"Single dose"} {o.duration?" · "+(o.bd_second?o.duration/24+" days":o.duration+" h duration"):""} · {o.note}</p>
          <p>Reported allergies · {alerts(p)}</p>
          {o.issue?<><p>Dispensed · {o.issue.pharmacist} · Batch {o.issue.batch} · {when(o.issue.issued)}</p>
            {snap.units.some(u=>u.unit===p.unit&&u.outpatient)&&<Collection key={o.id+"-"+p.chart_version} p={p} slot={o} done={()=>{tell("Collection recorded · "+who(p));reload()}}/>}</>:
            slot===o.id?<Issue p={p} slot={o} close={()=>open("")} finish={()=>{tell("Dispensed · "+who(p)+" · "+o.agent+" · "+when(o.due));reload()}}/>:
            <div className="wbuttons"><button disabled={!p.is_active} onClick={()=>{open(o.id);tell("")}}>Dispense dose</button></div>}
        </article>
      })}</>:selected?<div key={selected.id}>
        <h3>{who(selected)} · {selected.bed} · {selected.medical_record_number}</h3>
        <p>Reported allergies · {alerts(selected)}</p>
        {mode==="Doctor"?<Prescriptions key={version+"-"+selected.chart_version} id={selected.id} movement={selected.version} version={selected.chart_version} enabled={selected.is_active} label={who(selected)+" · "+selected.medical_record_number} reload={()=>{tell("Prescription update saved. Review pending doses in Pharmacy.");reload()}}/>:
          <Medication key={version} unit={selected.unit} people={people.filter(p=>p.unit===selected.unit)} focus={selected.id} refresh={refresh} nurseOnly afterSave={reload}/>}
      </div>:<p>Choose a patient to {mode==="Doctor"?"write a prescription.":"review dispensing and record administration."}</p>}
  </div>
}

function Collection({p,slot,done}:{p:P;slot:Slot;done:()=>void}){
  const [busy,set]=useState(false),[error,fail]=useState("")
  const [key]=useState(()=>crypto.randomUUID())
  return <form className="wedit" onSubmit={async e=>{
    e.preventDefault()
    if(busy)return
    const data=new FormData(e.currentTarget)
    set(true)
    try{
      const r=await fetch("/api/hospital/emar",{method:"POST",headers:{"Content-Type":"application/json","X-Ward-Key":String(data.get("key")).trim(),"Idempotency-Key":key},
        body:JSON.stringify({patient_id:p.id,movement:p.version,version:p.chart_version,simulation_only:true,kind:"collected",target:slot.id,author:"Training",note:"Outpatient collection confirmed"})})
      if(!r.ok)throw Error()
      done()
    }catch{fail("Collection unconfirmed. Check the pharmacist key and refresh the queue.")}
    finally{set(false)}
  }}>
    <label>Pharmacist training key<input name="key" type="password" required autoComplete="off"/></label>
    <label><input type="checkbox" required/> Confirm patient and handover of this dose</label>
    <button disabled={busy||!p.is_active}>Record outpatient collection</button>
    {error&&<p role="alert">{error}</p>}
  </form>
}
