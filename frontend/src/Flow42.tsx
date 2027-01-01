import {useState,useRef,useEffect} from "react"
import "./Flow42.css"
type Row={id:string;kind:string;fields:Record<string,string>;created:string;author:string;amends:string;reason:string;signer:string}
type Snapshot={flows:Record<string,[string[],Record<string,string[]>]>;items:Row[];movement:number;version:number;bed:string;active:boolean}
const kinds=["Ward round","Specialist referral","Emergency triage","Outpatient appointment","Theatre case","Blood bank"]
const stamp=(v:string)=>new Date(v).toLocaleString("en-GB",{dateStyle:"medium",timeStyle:"short",timeZone:"Africa/Nairobi"})
export function Queue42({patient}:{patient:(id:string)=>{label:string;link:React.ReactNode}|undefined}){
 type Item={kind:string;status:string;summary:string;patient_id:string;created:string}
 const [rows,set]=useState<Item[]>(),[filter,pick]=useState(""),[q,search]=useState(""),[msg,say]=useState("")
 const [tick,reload]=useState(0)
 useEffect(()=>{let alive=true
 fetch("/api/hospital/coordination",{cache:"no-store"}).then(async r=>{
 const d=await r.json()
 if(!r.ok||d.simulation_only!==true||!Array.isArray(d.items))throw Error()
 if(alive){set(d.items);say("")}
 }).catch(()=>{if(alive){say("Queue unavailable. Check the server.");set(undefined)}})
 return ()=>{alive=false}},[tick])
 const list=rows?.filter(r=>(!filter||filter===r.kind)&&[patient(r.patient_id)?.label,r.status,r.summary].join(" ").toLowerCase().includes(q.trim().toLowerCase()))
 if(filter===kinds[3]||filter===kinds[4])list?.sort((a,b)=>a.summary.localeCompare(b.summary))
 return <details className="flow42"><summary>Care coordination · {rows?rows.length+" open":"Hospital queues"}</summary>
 <p>All units · Simulation only · EAT · Open a patient to update their workflow.</p>
 <div className="actions42"><select aria-label="Queue" value={filter} onChange={e=>pick(e.target.value)}><option value="">All workflows</option>{kinds.map(k=><option key={k}>{k}</option>)}</select>
 <input placeholder="Name, MRN, status, unit reference or date" value={q} onChange={e=>search(e.target.value)}/><button onClick={()=>reload(t=>t+1)}>Refresh queue</button></div>
 {msg||(!list?"Loading…":!list.length?"No matching open entries":list.map((r,i)=>{const p=patient(r.patient_id);return <div key={i} className="row42">{p?.link}<small>{p?.label}</small><b>{r.kind} · {r.status}</b> {r.summary.replace(/(\d)T(\d)/,"$1 $2")} · Updated {stamp(r.created)}</div>}))}
 </details>
}
export default function Flow42({id,mrn,refresh,chart}:{chart:(ref:string)=>void;id:string;mrn:string;refresh:()=>void}){
 const [kind,pick]=useState(""),[d,set]=useState<Snapshot>(),[edit,open]=useState<Row|null>(),[status,step]=useState(""),[msg,say]=useState(""),[busy,lock]=useState(false)
 const retry=useRef({body:"",key:""}),sending=useRef(false)
 const url="/api/hospital/records/"+id
 async function load(k:string,message=""){
 lock(true);say("");pick(k);set(undefined);open(undefined)
 try{
 const r=await fetch(url,{cache:"no-store"}),v=await r.json()
 if(!r.ok||v.patient_id!==id||v.mrn!==mrn||v.simulation_only!==true||!v.flows?.[k])throw Error()
 set(v);say(message)
 }catch{say("Cannot reload the chart. Check History before retrying.")}finally{lock(false)}
 }
 const [fields,steps]=d?.flows[kind]||[[],{} as Record<string,string[]>]
 const options=edit?steps[edit.fields.Status]||[]:Object.keys(steps).slice(0,1)
 const history=d?.items.filter(n=>n.kind===kind)||[]
 const active=history.filter(n=>!history.some(t=>t.amends===n.id)&&steps[n.fields.Status])
 const bank=kind===kinds[5],theatre=kind===kinds[4]
 const role=bank?(["Requested","Cancelled"].includes(status)?"Doctor":["Rejected","Verified"].includes(status)?"LaboratoryVerifier":["Completed","Stopped"].includes(status)?"Nurse":"Laboratory"):kind===kinds[2]&&["Waiting","Reassessed"].includes(status)?"Nurse or Doctor":kind===kinds[3]&&["Booked","Arrived","Cancelled","Missed","Rescheduled"].includes(status)?"Administrator or Doctor":"Doctor"
 const blocked=kind===kinds[0]&&!d?.bed?"Start a stay first.":kind===kinds[2]&&!d?.bed?.startsWith("ED-")?"Select an Emergency department patient to start triage.":""
 async function save(e:React.FormEvent<HTMLFormElement>){
 e.preventDefault()
 if(!d||sending.current)return
 const form=new FormData(e.currentTarget),read=(k:string)=>String(form.get(k)||"").trim()
 const body=JSON.stringify({kind,version:d.version,movement:d.movement,simulation_only:true,fields:{Status:status,...Object.fromEntries(fields.map(k=>[k,read(k)]).filter(a=>a[1]))},amends:edit?.id||null,reason:edit?read("reason"):null,author:read("author")})
 if(retry.current.body!==body)retry.current={body,key:crypto.randomUUID()}
 sending.current=true;lock(true);say("")
 try{
 const r=await fetch(url,{method:"POST",redirect:"error",headers:{"Content-Type":"application/json","X-Ward-Key":read("token"),"Idempotency-Key":retry.current.key},body})
 const v=await r.json()
 if(!r.ok){say(typeof v.detail==="string"?v.detail:"Check the form.");return}
 if(v.id!==retry.current.key||v.patient_id!==id||v.simulation_only!==true)throw Error()
 refresh();await load(kind,"Saved · "+status)
 }catch{say("Save unconfirmed. Retry unchanged or check history.")}finally{sending.current=false;lock(false)}
 }
 return <article className="flow42"><h3>Care coordination</h3>
 <div className="actions42">{kinds.map(k=><button type="button" key={k} aria-pressed={kind===k} disabled={busy||edit!==undefined} onClick={()=>load(k)}>{k}</button>)}</div>
 {bank&&<p>One fictional unit per request · No compatibility checks. Use a unique SIM-BB- reference. Record volume only on the nursing chart.</p>}
 {theatre&&<p>Simulation schedule · Nairobi time · Check theatre, surgeon and patient before signing. This does not transfer a patient.</p>}
 {d&&edit===undefined&&<>
 <p>{kind} · {active.length} open · All stays · EAT</p>
 <div className="actions42">{blocked?<span>{blocked}</span>:<button disabled={busy||!d.active} onClick={()=>{open(null);step(Object.keys(steps)[0]);say("")}}>New {kind.toLowerCase()}</button>}<button disabled={busy} onClick={()=>load(kind)}>Refresh workflow</button></div>
 {active.map(n=><div className="row42" key={n.id}><b>{n.fields.Status} · {stamp(n.created)}</b>{fields.map(k=>n.fields[k]&&<div key={k}>{k} · {n.fields[k]}</div>)}<button disabled={busy||!d.active} onClick={()=>{open(n);step(steps[n.fields.Status][0]);say("")}}>Update status</button>{bank&&n.fields.Status==="Issued"&&<button type="button" onClick={()=>chart(n.fields["Unit reference"])}>Open transfusion chart</button>}</div>)}
 <details><summary>Signed history ({history.length})</summary>{history.map(n=><div className="row42" key={n.id}><b>{stamp(n.created)} · {n.author} · {n.signer}</b><p>{Object.entries(n.fields).map(([k,v])=>k+" · "+v).join(" | ")}</p>{n.reason}</div>)}</details></>}
 {d&&edit!==undefined&&<form onSubmit={save}><fieldset disabled={busy}>
 <legend>{kind} · {mrn} · Simulation only</legend>
 <p>Documentation only. This does not change beds, contact providers or assign triage categories automatically. Save before leaving the overview.</p>
 <label>Status<select value={status} onChange={e=>step(e.target.value)}>{options.map(o=><option key={o}>{o}</option>)}</select></label>
 {fields.map((k,i)=>{const required=bank?(i<3||status==="Reserved"&&[3,4].includes(i)||status==="Verified"&&i===5||status==="Issued"&&i===6||["Completed","Returned","Stopped","Rejected"].includes(status)&&i===7):theatre?(i<6||status==="Reviewed"&&i===6||status==="In theatre"&&i===7||status==="Recovery"&&[7,8,9].includes(i)||["Closed","Aborted"].includes(status)&&i===10):i<(kind===kinds[0]||kind===kinds[3]?4:3)||i===4&&["Consulted","Completed"].includes(status)||kind===kinds[2]&&i===4&&status==="Closed"
 if(bank&&!required&&!edit?.fields[k])return null
 const fixed=bank?!!edit&&(i<3||!required):theatre?i<6&&!!edit&&status!=="Rescheduled":kind===kinds[3]&&i<3&&!!edit&&status!=="Rescheduled"
 return <label key={k}>{k}{required?" *":""}{k.endsWith(" EAT")?<input type="datetime-local" name={k} required readOnly={fixed} defaultValue={edit?.fields[k]}/>:<textarea readOnly={fixed} required={required} name={k} maxLength={4000} defaultValue={edit?.fields[k]}/>}</label>})}
 {edit&&<label>Reason for update *<input name="reason" required maxLength={500}/></label>}
 <label>Recorded by *<input name="author" required maxLength={100}/></label>
 <label>{role} training key *<input type="password" name="token" required autoComplete="off"/></label>
 <label><input type="checkbox" required/> I checked the simulation patient and entry.</label>
 <div className="actions42"><button type="submit">Sign and save</button><button type="button" onClick={()=>{open(undefined);say("")}}>Cancel edit</button></div>
 </fieldset></form>}
 <div role="status">{msg}</div></article>
}
