import {useState,useEffect,useRef} from "react"
import "./Diagnostics.css"
export const catalogue:Record<string,string[]>={
 Laboratory:["Full blood count","Training panel","Blood group and Rh","Blood glucose","HbA1c","Urea and electrolytes","Renal function panel","Creatinine","Liver function panel","Lipid profile","Thyroid function panel","C-reactive protein","Urinalysis","Urine culture","Blood culture","Malaria microscopy","Stool analysis","Coagulation profile","Pregnancy test","Other laboratory test"],
 Imaging:["Chest X-ray","Limb X-ray","Abdominal X-ray","Abdominal ultrasound","Obstetric ultrasound","Pelvic ultrasound","Doppler ultrasound","CT head","CT chest","CT abdomen","MRI brain","MRI spine","Other imaging study"]
}
type Step={structured?:Structured;attachment?:boolean;id:string;seq:number;action:string;author:string;detail:string;signer:string;created:string;specimen:string|null}
export type Order30={rules?:Rules33;receipts?:Seen33;id:string;patient_id:string;first_name:string;last_name:string;medical_record_number:string;fields:Record<string,string>;version:number;state:string;author:string;bed:string|null;current_bed:string|null;events:Step[]}
const stamp=(s:string)=>new Date(s).toLocaleString("en-GB",{timeZone:"Africa/Nairobi"})+" EAT"
const name=(o:Order30)=>[o.first_name,o.last_name,"·",o.medical_record_number].join(" ")
export type Reading31={critical?:boolean;name:string;value:string;unit:string;low:string;high:string}
type Structured={parameters:Reading31[];technique:string;findings:string;impression:string}
const panels:Record<string,string[]>={
 "Full blood count":["Haemoglobin","Haematocrit","Red blood cells","White blood cells","Platelets","MCV","MCH","MCHC","RDW","Neutrophils","Lymphocytes","Monocytes","Eosinophils","Basophils"],
 "Urea and electrolytes":["Urea","Creatinine","Sodium","Potassium","Chloride","Bicarbonate"],
 "Renal function panel":["Urea","Creatinine","Sodium","Potassium","Chloride","Bicarbonate"],
 "Liver function panel":["ALT","AST","ALP","GGT","Total bilirubin","Direct bilirubin","Albumin","Total protein"],
 "Urinalysis":["Appearance","Colour","Specific gravity","pH","Protein","Glucose","Ketones","Blood","Nitrite","Leukocytes","Microscopy"],
 "Lipid profile":["Total cholesterol","HDL","LDL","Triglycerides"],
 "Thyroid function panel":["TSH","Free T4","Free T3"]
}
const words31=(s?:Structured)=>!s?"":s.parameters.length?s.parameters.map(p=>p.name+" · "+p.value+" "+p.unit+(p.low!==""?" · Reference "+p.low+" to "+p.high:"")).join("\n"):[s.technique&&"Technique · "+s.technique,"Findings · "+s.findings,"Impression · "+s.impression].filter(Boolean).join("\n")
export const released31=(o:Order30)=>o.state==="Verified"?o.events.find(e=>e.seq===o.version-1):undefined
export const result31=(o:Order30)=>[released31(o)?.detail,words31(released31(o)?.structured)].filter(Boolean).join("\n")
const picture31=(o:Order30,e:Step)=>"/api/hospital/diagnostic-image/"+o.patient_id+"/"+e.id
const units32:Record<string,string>=Object.fromEntries(panels["Full blood count"].map((k,i)=>[k,["g/dL","%","10^12/L","10^9/L","10^9/L","fL","pg","g/dL","%"][i]||"%"]))
function unit32(test:string,n:string){
 return test.trim().toLowerCase()==="full blood count"?Object.entries(units32).find(([k])=>k.toLowerCase()===n.trim().toLowerCase())?.[1]:""
}
function flag32(p:Reading31,test:string){
 if(p.critical)return "Critical"
 const u=unit32(test,p.name)
 if(u&&p.unit!==u)return "Check unit"
 const a=[p.value,p.low,p.high]
 if(!a.every(v=>typeof v==="string"&&v.trim()&&Number.isFinite(Number(v))))return "—"
 const [v,l,h]=a.map(Number)
 return l>h?"Check limits":v<l?"Low":v>h?"High":"Within range"
}
function Table32({rows,test,o,all}:{o:Order30;all:Order30[];rows:Reading31[],test:string}){
 return <div style={{overflowX:"auto"}}><table style={{width:"100%",textAlign:"left"}}><thead><tr>{["Parameter","Value","Unit","Interval","Flag","Previous · order time"].map(h=><th key={h}>{h}</th>)}</tr></thead>
 <tbody>{rows.map((p,i)=>{
 const f=flag32(p,test)
 return <tr key={i}><td>{p.name}</td><td>{p.value}</td><td>{p.unit}</td><td>{p.low!==""?p.low+" – "+p.high:"—"}</td><td><strong style={{fontSize:13,padding:"2px 5px",borderRadius:4,background:f==="Critical"?"#9a2035":"transparent",color:f==="Critical"?"white":f==="High"?"#ff8076":f==="Low"?"#ffc361":f==="Within range"?"#35cab1":f==="—"?"inherit":"#ffac58"}}>{f}</strong></td><td>{previous33(o,all,p)}</td></tr>
 })}</tbody></table></div>
}
function Lab31({test,prior,rules}:{rules:Rules33;test:string;prior?:Structured}){
 const [extra,add]=useState(0)
 const old=prior?.parameters||[]
 const names=old.map(p=>p.name)
 const fields=[...names,...Array.from(new Set([...(panels[test]||(old.length||Object.keys(rules).length?[]:[test])),...Object.keys(rules)])).filter(n=>!names.some(k=>k.toLowerCase()===n.toLowerCase())).slice(0,40-old.length),...Array<string>(extra).fill("")]
 return <>
 <small>{old.length?"Previous report restored. Check each entry against the synthetic source before submitting. ":""}Full blood count uses fixed training units. Leave unused rows blank. Flags compare only with entered limits.</small>
 {fields.map((n,i)=>{
 const p=old[i],rule=rules[n],u=rule?.unit||unit32(test,n),bad=p&&u&&p.unit!==u
 return <div key={i} className="params31">
 <label>{rule?"Training template · critical ≤ "+rule.bottom+" or ≥ "+rule.top:"Parameter"}<input name="parameter" defaultValue={n} readOnly={!!n} maxLength={80}/></label>
 <label>Value<input name="reading" defaultValue={p?.value} maxLength={120}/></label>
 <label>Unit<input name="measure" defaultValue={p?.unit||u} readOnly={!!u&&!bad} maxLength={32}/>
 {bad&&<strong role="alert">Previous unit {p.unit}. Check value and limits, then enter {u}. No conversion applied.</strong>}</label>
 <label>Lower<input name="low" readOnly={!!rule} defaultValue={rule?.low??p?.low} inputMode="decimal"/></label>
 <label>Upper<input name="high" readOnly={!!rule} defaultValue={rule?.high??p?.high} inputMode="decimal"/></label>
 </div>})}
 <button type="button" disabled={fields.length>=40} onClick={()=>add(extra+1)}>Add parameter</button>
 </>
}
function Imaging31(){
 return <>
 <label>Technique<input name="technique" maxLength={800}/></label>
 <label>Findings<textarea name="findings" required rows={4} maxLength={4000}/></label>
 <label>Impression<textarea name="impression" required rows={3} maxLength={2000}/></label>
 <label>Optional synthetic image · JPEG or PNG, up to 2 MiB and 4 megapixels<input type="file" accept="image/jpeg,image/png" name="picture"/></label>
 <small>No real patient images. The simulation stores a converted copy without file metadata. Visible labels remain.</small>
 </>
}
async function pack31(f:FormData,lab:boolean,test:string,rules:Rules33){
 if(lab){
  const values=(k:string)=>f.getAll(k).map(v=>String(v).trim())
  const parameters=values("parameter").map((name,i)=>({name,value:values("reading")[i],unit:values("measure")[i],low:values("low")[i],high:values("high")[i]})).filter(r=>r.value||!Object.hasOwn(rules,r.name)&&(r.low||r.high||r.unit&&!unit32(test,r.name)))
  for(const p of parameters){
   const unit=unit32(test,p.name)
   if(unit&&unit!==p.unit)throw Error(p.name+" requires "+unit+". Check the original value and limits.")
   if(unit&&p.value&&!Number.isFinite(Number(p.value)))throw Error("Enter a number for "+p.name)
  }
  if(!parameters.length||parameters.some(r=>!r.name||!r.unit||!r.value))throw Error("Enter at least one complete result with name, value and unit.")
  return {parameters}
 }
 const file=f.get("picture")
 let image=""
 if(file instanceof File&&file.size){
  if(file.size>2097152)throw Error("Image exceeds 2 MiB.")
  image=await new Promise<string>((resolve,reject)=>{
   const reader=new FileReader()
   reader.onload=()=>resolve(String(reader.result).split(",")[1])
   reader.onerror=()=>reject(Error("Unable to read image."))
   reader.readAsDataURL(file)
  })
 }
 return {technique:f.get("technique"),findings:f.get("findings"),impression:f.get("impression"),image}
}
export function Trends31({orders}:{orders:Order30[]}){
 const groups=new Map<string,{v:number;t:string;display:string}[]>()
 for(const o of orders){
  const e=released31(o)
  for(const p of e?.structured?.parameters||[]){
   if(!/^-?\d{1,12}(\.\d{1,8})?$/.test(p.value))continue
   const k=[o.fields.Investigation,p.name,p.unit].join(" · ")
   if(!groups.has(k))groups.set(k,[])
   groups.get(k)!.push({v:Number(p.value),display:p.value,t:o.events[o.events.length-1].created})
  }
 }
 const [choice,pick]=useState("")
 const keys=Array.from(groups.keys()),key=groups.has(choice)?choice:keys[0]
 const points=(groups.get(key)||[]).sort((a,b)=>Date.parse(a.t)-Date.parse(b.t))
 if(!points.length)return <small>No verified numeric measurements to compare yet.</small>
 const vs=points.map(p=>p.v),min=Math.min(...vs),max=Math.max(...vs)
 const coords=points.map((p,i)=>[points.length===1?160:14+292*i/(points.length-1),min===max?55:96-82*(p.v-min)/(max-min)])
 return <details className="trend31"><summary>Compare verified results</summary>
 <label>Test, parameter and unit<select value={key} onChange={e=>pick(e.target.value)}>{keys.map(k=><option key={k}>{k}</option>)}</select></label>
 <small>Verification order · equally spaced · {points.length} results</small>
 <svg role="img" aria-label={key+" trend"} viewBox="0 0 320 110" width="100%">
 <polyline points={coords.map(x=>x.join(",")).join(" ")} stroke="#269e94" strokeWidth="2" fill="none"/>
 {coords.map(([x,y],i)=><circle key={i} cx={x} cy={y} r="4" fill="currentColor"><title>{points[i].display}</title></circle>)}</svg>
 {points.map((p,i)=><p key={i}>{stamp(p.t)} · <b>{p.display}</b></p>)}
 </details>
}
type Rules33=Record<string,{unit:string;low:string;high:string;bottom:string;top:string}>
type Seen33=Record<string,{created:string;signer:string}>
type Update33={id:string;created:string;test:string;receipts:Seen33;critical:boolean}
export function Notice31({id,role,review}:{id:string;role:string;review?:()=>void}){
 return <Inbox33 key={id+role} id={id} role={role} review={review}/>
}
function Inbox33({id,role,review}:{id:string;role:string;review?:()=>void}){
 const [items,set]=useState<Update33[]>([]),[err,fail]=useState(""),[tick,refresh]=useState(0)
 useEffect(()=>{
  const ac=new AbortController()
  async function load(){
   try{
    const r=await fetch("/api/hospital/verified-updates/"+id,{cache:"no-store",signal:ac.signal})
    const d=await r.json()
    if(!r.ok||!d.simulation_only||d.patient_id!==id)throw Error()
    if(!ac.signal.aborted)set(d.items)
   }catch{if(!ac.signal.aborted)fail("Refresh to retry notifications.")}
  }
  void load();const timer=setInterval(load,30000)
  return ()=>{clearInterval(timer);ac.abort()}
 },[id,tick])
 if(!items.length&&!err)return null
 return <div className="notice31"><b>{role} · {items.filter(v=>!v.receipts?.[role]).length} unacknowledged</b>
 {review&&<button type="button" onClick={review}>View verified reports</button>}
 {items.map(v=><details key={v.id}><summary>{v.critical?"Critical simulation flag · ":""}{v.test} · {stamp(v.created)} · {v.receipts?.[role]?"Acknowledged":"Review"}</summary>
 {v.receipts?.[role]?<small>{v.receipts[role].signer} · {stamp(v.receipts[role].created)}</small>:
 <form onSubmit={async e=>{
    e.preventDefault()
    const form=e.currentTarget,key=String(new FormData(form).get("credential"))
    form.reset()
    try{
     const r=await fetch("/api/hospital/result-receipts/"+id+"/"+v.id+"/"+role,{method:"POST",headers:{"X-Ward-Key":key}})
     if(!r.ok||(await r.json()).event_id!==v.id)throw Error()
     fail("");refresh(i=>i+1)
    }catch{fail("Receipt unconfirmed. Check the role key and refresh.")}
 }}>
 <label><input type="checkbox" required/> I reviewed this verified report</label>
 <label>{role} training key<input type="password" required autoComplete="off" name="credential"/></label>
 <button type="submit">Acknowledge receipt</button></form>}</details>)}
 {err&&<p role="alert">{err}</p>}</div>
}
function minutes33(o:Order30){
 return Math.max(0,Math.round((Date.parse(o.events[o.events.length-1].created)-Date.parse(o.events[0].created))/60000))
}
function Stats33({items}:{items:Order30[]}){
 const completed=items.filter(o=>o.state==="Verified")
 const avg=completed.length?Math.round(completed.reduce((n,o)=>n+minutes33(o),0)/completed.length)+" min":"—"
 return <div style={{borderLeft:"3px solid #36cab2",padding:"8px 14px",marginBlock:10}}>
 <b>Department workload · All dates</b>
 <p>{items.length} requests · {items.filter(o=>!["Cancelled","Verified"].includes(o.state)).length} open · {avg} average order to verification</p>
 <small>Verified reports awaiting acknowledgement · {completed.filter(o=>!o.receipts?.Doctor).length} doctor · {completed.filter(o=>!o.receipts?.Nurse).length} nurse</small></div>
}
function previous33(o:Order30,all:Order30[],p:Reading31){
 if(o.state!=="Verified")return "—"
 for(const v of all.filter(v=>v.state==="Verified"&&v.patient_id===o.patient_id&&v.fields.Investigation===o.fields.Investigation&&v.id!==o.id&&Date.parse(v.events[0].created)<Date.parse(o.events[0].created)).sort((a,b)=>Date.parse(b.events[0].created)-Date.parse(a.events[0].created))){
 const entry=released31(v)?.structured?.parameters?.find(x=>x.name===p.name&&x.unit===p.unit)
 if(entry)return entry.value+" · "+stamp(v.events[0].created)
 }
 return "—"
}
function report(orders:Order30[]){
 if(!orders.length||orders.some(o=>o.state!=="Verified"))return
 const w=window.open("","_blank")
 if(!w){window.alert("Allow pop-ups to print.");return}
 w.document.title="Simulation report"
 const images:HTMLImageElement[]=[]
 for(const o of orders){
 const body=w.document.createElement("section")
 body.style.breakAfter="page"
 body.style.cssText="white-space:pre-wrap;overflow-wrap:anywhere;font:15px/1.7 Arial"
 body.textContent=["WARDLIGHT · SIMULATION ONLY · VERIFIED",name(o),o.id,o.fields.Investigation,"Indication · "+o.fields.Indication,"Requested by "+o.author,...o.events.filter(e=>!["Report","Returned"].includes(e.action)||e.seq===o.version-1).map(e=>[e.action,e.author,stamp(e.created),e.specimen,e.detail,e.structured?.parameters?.length?"":words31(e.structured)].filter(Boolean).join(" · "))].join("\n\n")
 body.style.breakInside="auto";body.style.breakAfter="page"
 w.document.body.append(body)
 const e=released31(o)
 const heading=w.document.createElement("h2")
 heading.textContent=o.fields.Investigation+"   /   "+o.medical_record_number
 heading.style.cssText="color:#155764;border-bottom:3px solid #18887a;padding-bottom:10px"
 body.prepend(heading)
 if(e?.structured?.parameters?.length){
 const table=w.document.createElement("table");table.style.cssText="width:100%;border-collapse:collapse;text-align:left"
 for(const row of [["Parameter","Value","Unit","Interval","Flag"],...e.structured.parameters.map(p=>[p.name,p.value,p.unit,p.low?p.low+" – "+p.high:"—",flag32(p,o.fields.Investigation)])]){
 const tr=table.insertRow()
 for(const text of row){const cell=tr.insertCell();cell.textContent=text;cell.style.cssText="padding:6px;border-bottom:1px solid #ccd"}
 }
 table.rows[0].style.background="#e1f3f3";body.append(table)
 }
 body.append("Order to verification · "+minutes33(o)+" min · Training only")
 if(e?.attachment){
   const img=w.document.createElement("img");img.src=new URL(picture31(o,e),window.location.origin).href;img.style.maxWidth="100%";img.alt="Synthetic attachment";body.append(img);images.push(img)
 }
 }
 Promise.all(images.map(i=>i.decode())).then(()=>{w.focus();w.print()}).catch(()=>w.alert("Image unavailable. Refresh the report and try again."))
}
function Entry({o,action,done}:{o:Order30;action:string;done:()=>void}){
 const [busy,set]=useState(false),[error,fail]=useState("")
 const retry=useRef({body:"",key:""})
 const lab=o.fields.Type==="Laboratory"
 const role=action==="Cancelled"?"Doctor":action==="Collected"?"Nurse or Laboratory":(lab?"Laboratory":"Radiology")+(["Verified","Returned"].includes(action)?"Verifier":"")
 const label:Record<string,string>={Collected:"Collect specimen",Received:"Receive specimen",Performed:"Record study",Report:"Submit report",Verified:"Verify result",Returned:"Return for correction",Cancelled:"Cancel order"}
 const prev=o.state==="Returned"?[...o.events].reverse().find(e=>e.action==="Report"):undefined
 const style=action==="Verified"?{background:"#116047",color:"white"}:action==="Returned"?{background:"#932e39",color:"white"}:undefined
 return <details><summary style={{...style,padding:10,borderRadius:7}}>{label[action]}</summary>
 <form onSubmit={async e=>{
  e.preventDefault()
  if(busy)return
  const form=new FormData(e.currentTarget)
  const read=(k:string)=>String(form.get(k)||"").trim()
  if(action==="Returned"){
    if(!read("detail"))return fail("Enter a correction reason.")
    if(!window.confirm("Return "+o.fields.Investigation+" for correction? This will withhold the result.\nReason: "+read("detail")))return
  }
  set(true);fail("")
  let structured
  try{if(action==="Report")structured=await pack31(form,lab,o.fields.Investigation,o.rules||{})}
  catch(ex){fail(ex instanceof Error?ex.message:"Check the report.");set(false);return}
  const body=JSON.stringify({structured,patient_id:o.patient_id,version:o.version,action,author:read("author"),detail:read("detail")||(action==="Report"?"Structured report":""),specimen:read("specimen").toUpperCase()||null,simulation_only:true})
  if(body!==retry.current.body)retry.current={body,key:crypto.randomUUID()}
  set(true);fail("")
  try{
   const r=await fetch("/api/hospital/investigations/"+o.id,{method:"POST",headers:{"Content-Type":"application/json","X-Ward-Key":read("key"),"Idempotency-Key":retry.current.key},body})
   const v=await r.json()
   if(!r.ok){fail(typeof v.detail==="string"?v.detail:"Check the form fields.");return}
   if(!v.simulation_only||v.id!==retry.current.key)throw Error()
   done()
  }catch{fail("Update unconfirmed. Refresh before changing the request.")}
  finally{set(false)}
 }}>
 <fieldset disabled={busy}>
 {action==="Collected"&&<label>Unique specimen reference<input name="specimen" required maxLength={64} pattern="[A-Za-z0-9]+(-[A-Za-z0-9]+)*"/></label>}
 {action==="Report"&&(lab?<Lab31 rules={o.rules||{}} prior={prev?.structured} test={o.fields.Investigation}/>:<Imaging31/>)}
 <label>{action==="Collected"?"Specimen type and collection notes":action==="Report"?"Comments (optional)":action==="Returned"?"Correction reason (required)":action==="Cancelled"?"Reason":action==="Verified"?"Verification comments":"Procedure or receipt notes"}<textarea defaultValue={action==="Report"?prev?.detail:undefined} name="detail" rows={4} maxLength={6000} required={action!=="Report"}/></label>
 <label>Recorded by<input name="author" required maxLength={100}/></label>
 <label>{role} training key<input type="password" name="key" required autoComplete="off"/></label>
 <label><input type="checkbox" required/> I checked this synthetic patient and request.</label>
 <button style={style} type="submit">{label[action]}</button>
 {error&&<p role="alert">{error}</p>}
 </fieldset></form></details>
}
export function Card30({o,doctor=false,done,all=[]}:{all?:Order30[];o:Order30;doctor?:boolean;done:()=>void}){
 const actions:Record<string,string[]>={Ordered:[o.fields.Type==="Laboratory"?"Collected":"Performed"],Collected:["Received"],Received:["Report"],Performed:["Report"],Returned:["Report"],Report:["Verified","Returned"]}
 return <article className="dx30">
 <small>{name(o)} · {o.current_bed||"No current bed"}</small>
 <h3>{o.fields.Investigation} · {o.state==="Report"?"Awaiting verification":o.state}</h3>
 <small>{o.id} · Ordered by {o.author} · {o.bed||"No bed at order"}</small>
 <p>{o.fields.Indication} {o.fields["Additional notes"]}</p>
 {o.events.map(e=><div className="dxstep" key={e.id}><b>{e.action} {e.specimen}</b> · {stamp(e.created)} · {e.author}
 {e.action!=="Ordered"&&<p>{e.detail}</p>}
 {e.structured?.parameters?.length?<Table32 all={e.seq===o.version-1?all:[]} o={o} rows={e.structured.parameters} test={o.fields.Investigation}/>:e.structured&&<p className="values31">{words31(e.structured)}</p>}
 {e.attachment&&<details><summary>View synthetic image</summary><img loading="lazy" width="480" style={{maxWidth:"100%"}} src={picture31(o,e)} alt="Synthetic study"/></details>}</div>)}
 {o.state==="Verified"&&<p>Order to verification · {minutes33(o)} min · {["Doctor","Nurse"].map(r=>r+" "+(o.receipts?.[r]?stamp(o.receipts[r].created):"pending")).join(" · ")}</p>}
 {o.state==="Verified"&&<button type="button" onClick={()=>report([o])}>Print verified report</button>}
 {(doctor?(o.state==="Ordered"?["Cancelled"]:[]):actions[o.state]||[]).map(a=><Entry action={a} o={o} done={done} key={o.version+a}/>)}
 </article>
}
export default function Diagnostics(){
 const [dept,choose]=useState("Laboratory"),[q,search]=useState(""),[filter,pick]=useState("Pending")
 const [items,store]=useState<Order30[]>(),[failed,fail]=useState(false),[v,bump]=useState(0)
 function reload(){store(undefined);fail(false);bump(n=>n+1)}
 useEffect(()=>{
  const ac=new AbortController()
  fetch("/api/hospital/investigations?department="+dept,{cache:"no-store",signal:ac.signal}).then(async r=>{
   const d=await r.json()
   if(!r.ok||!d.simulation_only||!Array.isArray(d.items))throw Error()
   if(!ac.signal.aborted)store(d.items)
  }).catch(()=>{if(!ac.signal.aborted)fail(true)})
  return ()=>ac.abort()
 },[v,dept])
 const shown=(items||[]).filter(o=>(filter==="All"||filter==="Pending"&&!["Verified","Cancelled"].includes(o.state)||filter===o.state)&&[name(o),o.current_bed,o.id,o.fields.Investigation,...o.events.map(e=>e.specimen)].join(" ").toLowerCase().includes(q.trim().toLowerCase()))
 return <section className="dx30">
 <small>Simulation only · Local requests · Times in East Africa Time</small>
 <div className="dxbar">{["Laboratory","Imaging"].map(t=><button key={t} aria-pressed={dept===t} onClick={()=>{choose(t);pick("Pending");search("");reload()}}>{t==="Imaging"?"Radiology":t}</button>)}
 <button onClick={reload}>Refresh queue</button></div>
 {items&&<Stats33 items={items}/>}
 <div style={{display:"grid",gridTemplateColumns:"repeat(auto-fit,minmax(125px,1fr))",gap:8,marginBlock:14}}>
 {["Ordered",...(dept==="Laboratory"?["Collected","Received"]:["Performed"]),"Report","Returned","Verified"].map(t=><button key={t} aria-pressed={filter===t} onClick={()=>{pick(t);search("")}} style={{display:"grid",padding:12,textAlign:"left",borderBottom:"3px solid "+(t==="Returned"?"#ff8076":t==="Report"?"#ffc361":"#35cab1")}}><strong style={{fontSize:22}}>{items?.filter(o=>o.state===t).length??"–"}</strong>{t==="Report"?"Awaiting verification":t}</button>)}
 </div>
 <details key={dept}><summary>Browse {dept==="Laboratory"?"test":"imaging"} catalogue</summary>
 {catalogue[dept].map(t=><div key={t} style={{marginBlock:10}}><button onClick={()=>{search(t);pick("All")}}>{t}</button> <small>{panels[t]?.join(" · ")}</small></div>)}</details>
 <div className="dxbar"><input aria-label="Search requests" placeholder="Patient, MRN, test or specimen" value={q} onChange={e=>search(e.target.value)}/>
 <select aria-label="Request status" value={filter} onChange={e=>pick(e.target.value)}>{["Pending","Ordered",...(dept==="Laboratory"?["Collected","Received"]:["Performed"]),"Report","Returned","Verified","Cancelled","All"].map(t=><option value={t} key={t}>{t==="Report"?"Awaiting verification":t}</option>)}</select></div>
 {failed?<p role="alert">Queue unavailable. Refresh to retry.</p>:!items?<p>Loading requests…</p>:<>
 <p>{shown.length} matching requests</p>
 {filter==="Verified"&&shown.length>0&&<button type="button" onClick={()=>report(shown)}>Print verified reports ({shown.length})</button>}
 {!shown.length&&<p>Open a patient → Doctor’s workspace → New entry → Investigation request.</p>}
 {shown.map(o=><Card30 all={items} o={o} key={o.id} done={reload}/>)}</>}
 </section>
}
