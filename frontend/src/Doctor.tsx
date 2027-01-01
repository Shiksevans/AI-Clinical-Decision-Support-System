import {Notice31,Trends31,Card30,catalogue,type Order30} from "./Diagnostics"
import {useEffect,useRef,useState} from "react"
import Prescriptions from "./Prescriptions"
import "./Doctor.css"
type Note={seq:number;id:string;kind:string;author:string;signer:string;bed:string|null;created:string;fields:Record<string,string>;amends:string|null;reason:string|null}
type Chart={investigations:Order30[];patient_id:string;mrn:string;active:boolean;sections:Record<string,string[]>;items:Note[];movement:number;version:number;bed:string|null;allergies:string[];medication_version:number}
type Props={embedded35?:boolean;id:string;name:string;allergies:string|null;history:string|null}
export default function Doctor(props:Props){
 const [open,toggle]=useState(false)
 if(props.embedded35)return <section className="doctor27"><Workspace {...props}/></section>
 return <section className="doctor27">
 <button type="button" className="dprimary" aria-expanded={open} onClick={()=>toggle(!open)}>{open?"Hide workspace":"Doctor’s workspace"}</button>
 {open&&<Workspace {...props}/>}</section>
}
function Workspace({id,name,allergies,history}:Props){
 const [data,set]=useState<Chart>(),[epoch,bump]=useState(0),[tab,go]=useState("History")
 const [dept,choose]=useState("")
 const [draft,edit]=useState<Note>(),[kind,pick]=useState("Consultation"),[error,fail]=useState(""),[busy,lock]=useState(false),[info,tell]=useState("")
 const retry=useRef({body:"",key:""})
 const url="/api/hospital/records/"+id
 function reload(){set(undefined);fail("");bump(n=>n+1)}
 useEffect(()=>{
  const ac=new AbortController()
  fetch(url,{cache:"no-store",signal:ac.signal}).then(async r=>{
   if(!r.ok)throw Error()
   const v=await r.json()
   if(v.patient_id!==id||!v.simulation_only)throw Error()
   if(!ac.signal.aborted)set(v)
  }).catch(()=>{if(!ac.signal.aborted)fail("Unable to load the record. Check the Block 27 server.")})
  return ()=>ac.abort()
 },[epoch,id,url])
 if(!data)return <p>{error||"Loading record…"} {error&&<button type="button" onClick={reload}>Retry</button>}</p>
 const d=data
 const replaced=new Set(d.items.map(x=>x.amends))
 function navigate(next:string,n?:Note){
   if(tab==="Write"&&!window.confirm("Leave this form and discard unsaved text?"))return
   go(next);choose(n?.fields.Type||"");edit(n);pick(n?.kind||"Consultation");fail("");tell("")
 }
 return <>
 <h3>{name} · {d.mrn}</h3>
 <small>{d.bed||"No active admission or visit"} · Simulation only · Times in EAT</small>
 <div className="dcontext">Registration history · {history||"Not recorded"}<br/>Registration allergies · {allergies||"Unknown"}<br/>Medication chart allergies · {d.allergies.join(" / ")||"Unknown"}</div>
 <Notice31 id={id} role="Doctor" review={tab==="Write"||busy?undefined:()=>{go("Results");reload()}}/>
 {tab!=="Write"&&tab!=="Prescriptions"&&!busy&&d.active&&<>
 <button hidden type="button" data-quick="request" onClick={()=>{navigate("Write");pick("Investigation request")}}/>
 <button hidden type="button" data-quick="clerk" onClick={()=>navigate("Write")}/>
 <button hidden type="button" data-quick="progress" onClick={()=>{navigate("Write");pick("Progress note")}}/>
 <button hidden type="button" data-quick="rx" onClick={()=>navigate("Prescriptions")}/>
 </>}
 <div className="dtabs">{["History","Write","Prescriptions","Results"].map(t=><button type="button" key={t} disabled={busy||t===tab||(t==="Write"&&!d.active)} onClick={()=>navigate(t)}>{t==="Write"?"New entry":t}</button>)}</div>
 {info&&<p role="status">{info}</p>}
 {tab==="Results"?<>
 <button type="button" onClick={reload}>Refresh results</button>
 <Trends31 orders={d.investigations}/>
 {!d.investigations.length&&<p>No submitted investigations.</p>}
 {d.investigations.map(o=><Card30 doctor key={o.id} o={o} done={reload}/>)}</>:tab==="History"?<>
 <button type="button" onClick={reload}>Refresh history</button>
 {!d.items.length&&<p>No doctor entries yet.</p>}
 {d.items.map(n=><article key={n.id}>
 <strong>#{n.seq} · {n.kind}{replaced.has(n.id)?" · Superseded":""}</strong>
 <small>{n.author} · {n.signer} · {new Date(n.created).toLocaleString("en-GB",{timeZone:"Africa/Nairobi"})} EAT · {n.bed||"No location"}</small>
 {n.amends&&<p>Amends #{d.items.find(x=>x.id===n.amends)?.seq} · {n.reason}</p>}
 {Object.entries(n.fields).map(([k,v])=><div className="dvalue" key={k}><b>{k}</b>{v}</div>)}
 {d.sections[n.kind]&&!replaced.has(n.id)&&!d.investigations.some(o=>o.id===n.id)&&d.active&&<button type="button" onClick={()=>navigate("Write",n)}>Amend entry</button>}
 </article>)}</>:tab==="Prescriptions"?d.bed&&d.active?<div className="ward23"><Prescriptions id={id} label={name+" · "+d.mrn} movement={d.movement} version={d.medication_version} enabled={d.active} reload={reload}/></div>:<p>Start an admission or outpatient visit to prescribe.</p>:
 <form onSubmit={async e=>{
  e.preventDefault()
  if(busy)return
  const f=new FormData(e.currentTarget)
  const read=(k:string)=>String(f.get(k)||"").trim()
  const fields=Object.fromEntries(d.sections[kind].map(k=>[k,read(k)]).filter(pair=>pair[1]))
  if(!Object.keys(fields).length){fail("Enter at least one field.");return}
  const body=JSON.stringify({dispatch:kind==="Investigation request"&&!draft,fields,kind,author:read("author"),simulation_only:true,version:d.version,movement:d.movement,amends:draft?.id||null,reason:read("reason")||null})
  if(body!==retry.current.body)retry.current={body,key:crypto.randomUUID()}
  lock(true);fail("")
  try{
   const r=await fetch(url,{method:"POST",headers:{"Content-Type":"application/json","X-Ward-Key":read("key"),"Idempotency-Key":retry.current.key},body})
   const result=await r.json()
   if(!r.ok){fail(typeof result.detail==="string"?result.detail:"Check fields and author.");return}
   if(result.id!==retry.current.key||result.patient_id!==id)throw Error()
   retry.current={body:"",key:""};tell("Saved · "+kind);go(kind==="Investigation request"&&!draft?"Results":"History");choose("");edit(undefined);reload()
  }catch{fail("Save unconfirmed. Retry unchanged or check history.")}
  finally{lock(false)}
 }}>
 <fieldset disabled={busy}>
 <label>Entry type<select disabled={!!draft} value={kind} onChange={e=>{pick(e.target.value);choose("")}}>{Object.keys(d.sections).map(k=><option key={k}>{k}</option>)}</select></label>
 <small>{kind==="Investigation request"&&!draft?"This submits a synthetic order to the local department queue. Choose one investigation per order.":"Documentation only. Amendments do not dispatch new orders."}</small>
 {d.sections[kind].map(k=><label key={kind+k}>{kind==="Consultation"&&["Presenting complaint","Physical examination","Provisional diagnosis"].includes(k)&&<strong style={{display:"block",fontSize:"1.1rem",marginTop:12}}>{k==="Presenting complaint"?"History taking":k==="Physical examination"?"Examination and review":"Diagnosis and plan"}</strong>}{k}{k==="Type"?<select name={k} onChange={e=>choose(e.target.value)} required defaultValue={draft?.fields[k]||""}><option value="">Choose type</option><option>Laboratory</option><option>Imaging</option></select>:k==="Investigation"?<><input key={dept} list={"catalogue"+id} name={k} required maxLength={200} placeholder="Choose or type an investigation" defaultValue={draft?.fields[k]||""}/><datalist id={"catalogue"+id}>{(catalogue[dept]||[]).map(test=><option key={test} value={test}/>)}</datalist></>:<textarea rows={2} required={["Investigation","Indication"].includes(k)} name={k} maxLength={4000} defaultValue={draft?.fields[k]||""}/>}</label>)}
 {draft&&<label>Reason for amending #{draft.seq}<input required name="reason" maxLength={500}/></label>}
 <label>Doctor name<input required name="author" maxLength={100}/></label>
 <label>Doctor training key<input required type="password" name="key" autoComplete="off"/></label>
 <label><input required type="checkbox"/> I verified the synthetic patient and entry</label>
 <button className="dprimary" type="submit">{busy?"Saving…":kind==="Investigation request"&&!draft?"Submit request":"Save entry"}</button>
 </fieldset></form>}
 {error&&<p role="alert">{error}</p>}
 </>
}
