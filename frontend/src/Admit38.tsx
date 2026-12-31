import {useState,useRef} from "react"
const clinic=(code?:string|null)=>(code||"").startsWith("XOP")||['DENT', 'ENT', 'EYE', 'REN', 'PT', 'GOP'].includes((code||"").split("-")[0])
type Bed={state:string;version:number;reason:string|null;recorder:string;changed:string;code:string;unit:string;label:string;department:string}
type Patient={date_of_birth:string;sex:string;id:string;first_name:string;last_name:string;medical_record_number:string;is_active:boolean;bed:string|null;admitted_at:string|null;alerts:number|null;version:number}
type Census={activity:Record<string,Activity>;beds:Bed[];people:Patient[];today:Record<string,number>;simulation_only:boolean}
const name=(p:Patient)=>p.first_name+" "+p.last_name
const labels:Record<string,string>={admit:"Admit",transfer:"Transfer",discharge:"Discharge"}
type Activity=Record<string,number>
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


export default function Admit38({id,mrn,refresh}:{id:string;mrn:string;refresh:()=>void}){
 const [form,set]=useState<{p:Patient;data:Census}>(),[msg,say]=useState(""),[busy,lock]=useState(false)
 async function load(){
 lock(true);say("")
 try{
 const r=await fetch("/api/hospital/wards",{cache:"no-store",redirect:"error"})
 const data:Census=await r.json()
 const p=data.people.find(v=>v.id===id&&v.medical_record_number===mrn)
 if(!r.ok||data.simulation_only!==true||!p?.is_active||p.bed||!Number.isInteger(p.version))throw Error()
 set({p,data})
 }catch{say("Admission unavailable. Refresh the patient and check Wards & Units.")}finally{lock(false)}
 }
 return <article className="care38">{form?<Movement action="admit" unit="" {...form} close={()=>set(undefined)} done={s=>{say(s);set(undefined);refresh()}}/>:<button disabled={busy} onClick={load}>Admit patient / Start visit</button>}<span role="status">{msg}</span></article>
}
