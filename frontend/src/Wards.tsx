import Operations48 from "./Operations48"
import {Queue42} from "./Flow42"
import Nursing,{NursingHistory} from "./Nursing"
import {useEffect,useRef,useState} from "react"
import {BedDouble,ArrowLeft,ArrowRight,Hospital,Search} from "lucide-react"
import PatientProfile from "./PatientProfile"
import "./Wards.css"

const clinic=(code?:string|null)=>(code||"").startsWith("XOP")||['DENT', 'ENT', 'EYE', 'REN', 'PT', 'GOP'].includes((code||"").split("-")[0])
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
type Entry={at:string;actor:string;resource:string;section?:string;term?:string;codes:string[];reason:string}
function Capacity({locations,finish}:{locations:Bed[];finish:(code:string,msg:string)=>void}){
  const unit=locations[0]
  const [busy,set]=useState(false),[error,fail]=useState(""),[visits,visit]=useState(false)
  const [history,show]=useState<Entry[]>()
  const last=useRef({key:"",body:""})
  useEffect(()=>{
    if(!unit)return
    const ac=new AbortController()
    fetch("/api/hospital/capacity/"+unit.unit,{signal:ac.signal,cache:"no-store"}).then(async r=>{
      if(!r.ok)throw Error()
      show(await r.json())
    }).catch(()=>{if(!ac.signal.aborted)fail("History unavailable. Refresh beds.")})
    return ()=>ac.abort()
  },[unit?.unit])
  return <div>
    <details className="wedit" style={{marginBlock:12}}>
      <summary style={{cursor:"pointer",display:"inline-flex",alignItems:"center",gap:8,fontWeight:700,padding:"12px 18px",borderRadius:9,background:"#46ddc4",color:"#092531",maxWidth:"100%",boxSizing:"border-box"}}>
        <span aria-hidden="true">＋</span>{unit?(clinic(unit.unit)?"Add spaces":"Add beds"):"Create ward or department"}
      </summary>
      <p>Simulation only · Administrator key required. Temporary spaces remain active until deactivated.</p>
    <form onSubmit={async e=>{
      e.preventDefault()
      if(busy)return
      const f=new FormData(e.currentTarget)
      const read=(s:string)=>String(f.get(s)||"").trim()
      const code=unit?.unit||((visits?"XOP":"")+read("unit").toUpperCase())
      if(!unit&&!visits&&code.startsWith("XOP")){fail("XOP is reserved for outpatient units.");return}
      const body=JSON.stringify({unit:code,label:unit?.label||read("label"),department:unit?.department||read("department"),expected:locations.length,
        template:read("template")||"GEN",amount:Number(read("amount")),resource:read("resource"),section:read("section"),term:read("term"),reason:read("reason"),confirmed:true,simulation_only:true})
      if(last.current.body!==body)last.current={body,key:crypto.randomUUID()}
      set(true);fail("")
      try{
        const r=await fetch("/api/hospital/capacity",{method:"POST",headers:{"Content-Type":"application/json","X-Ward-Key":read("key"),"Idempotency-Key":last.current.key},body})
        const result=await r.json()
        if(!r.ok){fail(typeof result.detail==="string"?result.detail:"Check all fields.");return}
        finish(code,"Added "+result.codes.length+" spaces · "+result.codes[0]+" to "+result.codes.at(-1))
      }catch{fail("Save unconfirmed. Refresh before changing the request.")}
      finally{set(false)}
    }}><fieldset disabled={busy}>
      {!unit&&<>
        <label>Encounter type<select onChange={e=>visit(e.target.value==="visit")}><option value="stay">Inpatient</option><option value="visit">Outpatient</option></select></label>
        <label>Unit code {visits?"(XOP prefix added)":""}<input name="unit" required pattern="[a-zA-Z][a-zA-Z0-9]{1,6}" placeholder="2 to 7 letters or digits"/></label>
        <label>Assessment template<select name="template"><option value="GEN">General assessment</option><option value="MEDM">Male medical</option><option value="MEDF">Female medical</option><option value="SUR">Surgical</option><option value="LAB">Labour</option><option value="MAT">Maternity</option><option value="PN">Postnatal</option><option value="NBU">Newborn</option><option value="NICU">Neonatal ICU</option><option value="PAED">Paediatric</option><option value="PICU">Paediatric ICU</option><option value="ICU">Intensive care</option><option value="HDU">High dependency</option><option value="ED">Emergency</option><option value="ORTH">Orthopaedics</option><option value="REN">Renal and dialysis</option><option value="CARD">Cardiology</option><option value="PSY">Psychiatry</option><option value="ONC">Oncology</option><option value="BURN">Burns</option><option value="DENT">Dental</option><option value="ENT">Ear nose and throat</option><option value="EYE">Ophthalmology</option><option value="GYN">Gynaecology</option><option value="OT">Theatre recovery</option><option value="ISO">Isolation</option><option value="PT">Physiotherapy</option><option value="GOP">Outpatient</option><option value="OPD">Day observation</option></select></label>
        <label>Unit name<input name="label" required maxLength={80}/></label>
        <label>Department<input name="department" required maxLength={80}/></label>
      </>}
      <label>Number to add<input name="amount" type="number" min="1" max="100" required/></label>
      <label>Bed or space type<input name="resource" placeholder="Bed, chair or station" required maxLength={60}/></label>
      <label>Room or section<input name="section" required maxLength={80}/></label>
      <label>Duration<select name="term"><option>Permanent</option><option>Temporary</option></select></label>
      <label>Reason<input name="reason" required maxLength={500}/></label>
      <label>Administrator training key<input name="key" type="password" autoComplete="off" required/></label>
      <label><input type="checkbox" required/> Space and resources confirmed for this simulation</label>
      <button type="submit" className="wa">Confirm expansion</button>
    </fieldset></form></details>
    {error&&<p role="alert">{error}</p>}
    {unit&&<details><summary style={{cursor:"pointer"}}>Capacity and status history</summary>
      {history?.length===0&&<p>No changes recorded.</p>}
      {history?.map((h,i)=><p style={{overflowWrap:"anywhere"}} key={i}>{stamp(h.at)} · {h.codes.join(", ")} · {h.resource} {h.section} {h.term} · {h.actor} · {h.reason}</p>)}
    </details>}
  </div>
}
function BedChange({bed,close,done}:{bed:Bed;close:()=>void;done:()=>void}){
  const [busy,set]=useState(false)
  const [msg,fail]=useState("")
  const [state,select]=useState("")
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
        const response=await fetch("/api/hospital/beds/"+bed.code,{method:"POST",headers:{"X-Ward-Key":String(f.get("key")||"").trim(),"X-Resources-Confirmed":f.has("confirm")?"yes":"no","Content-Type":"application/json"},
          body:JSON.stringify({version:bed.version,simulation_only:true,state:f.get("state"),reason:f.get("reason"),recorder:f.get("recorder")})})
        if(response.status===403){fail("Administrator key required.");return}
        if(!response.ok)throw Error()
        done()
      }catch{fail("Change unconfirmed. Close, refresh and check the bed status.")}
      finally{set(false)}
    }}>
      <fieldset disabled={busy}>
        <label>New bed status<select onChange={e=>select(e.target.value)} required name="state" defaultValue=""><option value="">Choose status</option>
          {["available","cleaning","maintenance","reserved","inactive"].filter(s=>s!==bed.state).map(s=><option key={s}>{s}</option>)}</select></label>
        {(state==="inactive"||bed.state==="inactive")&&<>
        <label>Administrator training key<input type="password" name="key" autoComplete="off" required/></label>
        <label><input name="confirm" type="checkbox" required/> Confirm resource status</label></>}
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
    <p key={m.seq}><b>{clinic(m.destination)&&m.action==="admit"?"Visit started":clinic(m.origin)&&m.action==="discharge"?"Visit ended":labels[m.action]} · {m.origin??"Outside"} → {m.destination??"Outside"}</b>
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
    <h3>{clinic(target)&&action==="admit"?"Start visit":clinic(p.bed)&&action==="discharge"?"End visit":labels[action]} · {name(p)}</h3>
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
          <label>Destination unit<select required value={target} onChange={e=>pick(e.target.value)}><option value="">Choose ward</option>
            {data.beds.filter((b,i,a)=>a.findIndex(x=>x.unit===b.unit)===i&&(!p.bed||clinic(p.bed)===clinic(b.unit))).map(b=><option key={b.unit} value={b.unit}>{b.label}{clinic(b.unit)?" · Outpatient":""}</option>)}
          </select></label>
          <label>{clinic(target)?"Consultation space":"Available bed"}<select key={target} required name="bed" defaultValue=""><option value="">{target&&!free.length?"Unit full":"Choose location"}</option>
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
  const {beds:all,people,today}=data
  const beds=all.filter(b=>b.state!=="inactive")
  const units=all.filter((b,i)=>all.findIndex(x=>x.unit===b.unit)===i)
  const active=people.filter(p=>p.bed)
  const selected=units.find(b=>b.unit===unit)
  const here=all.filter(b=>b.unit===unit)
  const inUnit=(p:Patient,code:string)=>p.bed?.startsWith(code+"-")
  const freeCount=here.filter(b=>b.state==="available"&&!active.some(p=>p.bed===b.code)).length
  const group=units.filter(b=>(!dep||dep===b.department)&&([b.label,b.unit,b.department].join(" ").toLowerCase().includes(q.toLowerCase().trim())||active.some(p=>inUnit(p,b.unit)&&matches(p,q))))
  const rows=people.filter(p=>matches(p,q)&&(list?(status==="all"||(status==="in"?!!p.bed:!p.bed&&p.is_active)):inUnit(p,unit)))
  if(!list)rows.sort((a,b)=>String(a.bed).localeCompare(String(b.bed)))
  const daily=data.activity?.[unit]||{}
  const blocked=beds.filter(b=>b.state!=="available").length
  const percent=beds.length?Math.round(1000*active.length/beds.length)/10:0
  return <div className="ward23">
    {!unit&&!edit&&!bedEdit&&<Operations48/>}
    {!unit&&!edit&&!bedEdit&&<Queue42 patient={id=>{const p=people.find(x=>x.id===id);return p?{label:[name(p),p.medical_record_number,p.bed].join(" · "),link:<PatientProfile id={p.id} name={name(p)} reload={load}/>}:undefined}}/>}
    <div className="wsummary">{[["Inpatients",active.filter(p=>!clinic(p.bed)).length],["Visits",active.filter(p=>clinic(p.bed)).length],["Free spaces",beds.length-active.length-blocked],["Occupancy",percent+"%"],["Check-ins",today.admit],["Transfers",today.transfer],["Check-outs",today.discharge]].map(([k,v])=>
      <div key={k}><small>{k}</small><strong>{v}</strong></div>)}</div>
    <small>Simulation only · {blocked} spaces on hold · Movement totals are for today in East Africa Time. Bed discharge is separate from clinical care plans.</small>
    {notice&&<p role="status">{notice}</p>}{error&&<p role="alert">{error}</p>}
    <div className="wbar">
      {(list||unit)&&!edit&&!bedEdit&&<button onClick={()=>{manage(undefined);change(undefined);filter("");navigate("",false)}}><ArrowLeft size={16}/> All units</button>}
      <h2>{list?"Admissions directory":selected?.label??"Departments"}</h2>
      {!list&&!edit&&!bedEdit&&<button className="wa" onClick={()=>{navigate(unit,true);scope("out")}}>{clinic(unit)?"Start visit":"Admit patient"}</button>}
      <button onClick={load}>Refresh beds</button>
    </div>
    {!list&&!edit&&!bedEdit&&<>
      {selected&&<p role="status"><b>{freeCount?freeCount+" free":"No free spaces"}</b> · {here.filter(b=>b.state!=="inactive").length} active · {here.filter(b=>b.state==="inactive").length} inactive</p>}
      <Capacity key={unit+"-"+version} locations={here} finish={(code,msg)=>{navigate(code,false);tell(msg);load()}}/>
    </>}
    {bedEdit&&<BedChange bed={bedEdit} close={()=>manage(undefined)} done={()=>{tell("Status updated · "+bedEdit.code);manage(undefined);load()}}/>}
    {edit&&<Movement key={edit.p.id+edit.action} {...edit} unit={unit} data={data} close={()=>change(undefined)} done={s=>{tell(s);change(undefined);load();if(list)scope("all")}}/>}
    {!edit&&!bedEdit&&<>
      {list&&registered&&q===registered&&<p>Registration saved. Select Admit to choose a ward and bed, or clear the search to return to all patients.</p>}
      {!list&&!unit&&<details className="compare24"><summary>Department occupancy · all units</summary>
        {[...new Set(all.map(b=>b.department))].sort().map(d=>{
          const subset=beds.filter(b=>b.department===d)
          const used=subset.filter(b=>active.some(p=>p.bed===b.code)).length
          return <button key={d} onClick={()=>{filter(d);search("")}}><span>{d} · {used}/{subset.length}</span><progress value={used} max={subset.length||1}/><b>{Math.round(100*used/(subset.length||1))}%</b></button>
        })}
      </details>}
      <div className="wbar">
        <label className="wfind"><Search size={16}/><input type="search" aria-label="Search wards or patients" placeholder={unit||list?"Name, MRN or bed":"Find a ward, unit or patient"} value={q} onChange={e=>{search(e.target.value);go(0)}}/></label>
        {list?<select aria-label="Admission status" value={status} onChange={e=>{scope(e.target.value);go(0)}}><option value="all">All patients</option><option value="in">Admitted or visiting</option><option value="out">Available for admission or visit</option></select>:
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
            <b>{b.label}</b>{clinic(b.unit)&&<small>Outpatient · {b.unit==="DENT"?"chairs":b.unit==="REN"?"stations":"consultation spaces"}</small>}<span className="wtop"><BedDouble size={18}/>{occupants.length} of {n} occupied</span>
            <progress max={n||1} value={occupants.length} aria-label={b.label+" occupancy"}/>
            <span className="wtop">{n-occupants.length-held||"No"} free · {held} held <span>{alerts===null?"Alerts unavailable":alerts+" open alerts"}</span></span>
          </button>
        })}
      </div>:<>
        {!list&&selected&&<>{clinic(unit)&&<p>Outpatient visit · Complete dispensing and collection before ending a visit. Ending it removes pending doses from the active queue.</p>}
          <div className="wbar">
            <button className="wa" onClick={()=>openStation(!station)}>{station?"Hide nursing station":"Nursing station"}</button>
            <Handover label={selected.label} beds={here.filter(b=>b.state!=="inactive")} roster={here.flatMap(b=>active.filter(p=>p.bed===b.code))}/>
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
            {p.is_active&&<button disabled={!!error} onClick={()=>change({p,action:p.bed?"transfer":"admit"})}>{p.bed?"Transfer":clinic(unit)?"Start visit":"Admit"}</button>}
            {p.bed&&<button disabled={!!error} onClick={()=>change({p,action:"discharge"})}>{clinic(p.bed)?"End visit":"Discharge"}</button>}
            <button onClick={()=>history(view===p.id?"":p.id)}>History</button>
          </div>
          {view===p.id&&<><History id={p.id}/><NursingHistory id={p.id}/></>}
        </div>)}
        {rows.length>12&&<div className="wbar"><button disabled={!page} onClick={()=>go(page-1)}>Previous</button>Page {page+1} of {Math.ceil(rows.length/12)}<button disabled={(page+1)*12>=rows.length} onClick={()=>go(page+1)}>Next</button></div>}
      </>}
    </>}
  </div>
}
