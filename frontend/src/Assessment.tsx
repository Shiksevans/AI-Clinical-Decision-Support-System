import {Notice31,result31} from "./Diagnostics"
import {useState,useRef,useEffect} from "react"
import "./Assessment.css"
type Fields=Record<string,string>
type Note={id:string;seq:number;author:string;signer:string;kind:string;movement:number;bed:string;day:string;shift:string;created:string;fields:Fields;reason:string;amends:string;template:string;signed:boolean}
type Event={id:string;target:string;kind:string;body:string;day:string;shift:string;movement:number;due:string;created:string}
type Chart={specialty?:import("./Specialty37").Context37;investigations:import("./Diagnostics").Order30[];charts:string[];volumes:VolumeSpec;patient_id:string;name:string;mrn:string;sex:string;dob:string;registered:string;allergies:string;movement:number;bed:string;admission:number;admitted:string;version:number;template:string;label:string;forms:Record<string,Fields>;entries:Note[];doctors:Note[];events:Event[];meds:{kind:string;agent:string;note:string;due:string;quantity:number;dose_unit:string;route:string;issue:unknown}[];vitals:Fields[];maternity:Fields[]}
type Target={patient_id:string;movement:number}
const time=(s:string)=>new Date(s).toLocaleString("en-GB",{timeZone:"Africa/Nairobi",dateStyle:"medium",timeStyle:"short"})+" EAT"
const pairs=(fields:Fields)=>Object.entries(fields).map(([k,v])=>k+" · "+v).join("\n")
const identity=(d:Chart)=>[d.name,d.mrn,d.bed||"No active stay",d.sex,d.dob].join(" · ")
const line=(n:Note)=>[n.kind+" #"+n.seq,n.bed,n.template,n.day,n.shift,n.author,n.signer,time(n.created)].filter(Boolean).join(" · ")+"\n"+pairs(n.fields)+(n.reason?"\nRevision · "+n.reason:"")
const current=(rows:Note[])=>rows.filter(n=>!rows.some(o=>o.amends===n.id))
export async function read(t:Target){
 const r=await fetch("/api/hospital/assessments/"+t.patient_id,{cache:"no-store"})
 if(!r.ok)throw Error()
 const d=await r.json()
 if(!Array.isArray(d.charts))throw Error()
 if(!d.simulation_only||d.patient_id!==t.patient_id||(t.movement&&t.movement!==d.movement))throw Error()
 return d as Chart
}
function printReport(title:string,pages:string[]){
 const w=window.open("","_blank")
 if(!w)throw Error()
 w.document.title=title
 pages.forEach((s,i)=>{
  const section=w.document.createElement("section")
  section.style.cssText="font:14px/1.5 Arial;white-space:pre-wrap;overflow-wrap:anywhere;"+(i?"break-before:page":"")
  section.textContent="WARDLIGHT   /   SIMULATION ONLY\n"+title+" · "+time(new Date().toISOString())+"\n\n"+s
  w.document.body.append(section)
 })
 w.focus();w.print()
}
type VolumeSpec=Record<string,[string,string]>
function totals29(d:Chart,day:string,shift:string){
 const amounts=[0,0],counts=[0,0]
 for(const n of current(d.entries)){
  const spec=d.volumes[n.kind]
  if(!spec||!n.signed||n.movement<d.admission||n.day!==day||(shift&&n.shift!==shift)||n.fields["Include in balance"]!=="Yes")continue
  const i=spec[0]==="in"?0:1
  amounts[i]+=Math.round(Number(n.fields[spec[1]])*100);counts[i]++
 }
 return counts[0]+counts[1]?"Intake "+(counts[0]?amounts[0]/100+" mL":"unrecorded")+" · Output "+(counts[1]?amounts[1]/100+" mL":"unrecorded")+" · Recorded balance "+(amounts[0]-amounts[1])/100+" mL":"No signed volumes included"
}
const local29=()=>new Date(Date.now()+10800000).toISOString().slice(0,19)
function chartDefaults(k:string){return {"Observed EAT":local29(),...(k.startsWith("Fluid ")?{"Include in balance":"Yes"}:{})}}

function summary(d:Chart,day:string,shift:string){
 const notes=current(d.entries).filter(n=>n.signed&&n.movement>=d.admission)
 const docs=current(d.doctors).filter(n=>n.movement>=d.admission)
 const tasks=d.events.filter(e=>e.due&&!d.events.some(x=>x.target===e.id))
 const assignment=d.events.find(e=>e.kind==="assign"&&e.day===day&&e.shift===shift&&e.movement===d.movement)
 const now=new Date(Date.now()+10800000).toISOString().slice(0,10)
 const age=d.dob?Number(now.slice(0,4))-Number(d.dob.slice(0,4))-Number(now.slice(5)<d.dob.slice(5)):null
 return [identity(d)+(age===null?"":" · Age "+age+" y"),
  day+" · "+shift+" · Nurse "+(assignment?.body||"unassigned"),
  d.admitted?"Admitted "+time(d.admitted)+" · "+Math.max(0,Math.floor((Date.now()-Date.parse(d.admitted))/3600000))+" hours":"No active admission",
  "SIGNED FLUID ENTRIES · "+totals29(d,day,shift),
  "REGISTRATION\nHistory · "+(d.registered||"Not recorded")+"\nAllergies · "+(d.allergies||"Unknown"),
  "MEDICATION ALLERGIES\n"+(d.meds.filter(m=>m.kind==="allergy").map(m=>m.agent+" · "+m.note).join("\n")||"Unknown"),
  "KARDEX · Latest signed requirements for this stay\n"+(notes.filter(n=>n.kind==="Kardex").slice(0,1).map(line).join("")||"No signed Kardex"),
  "OUTSTANDING TASKS · Review across shifts\n"+(tasks.map(t=>t.body+" · "+time(t.due)).join("\n")||"None listed"),
  "OUTSTANDING DOSES\n"+(d.meds.filter(m=>m.kind==="order").map(m=>[m.agent,m.quantity,m.dose_unit,m.route,time(m.due),m.issue?"Dispensed":"Awaiting pharmacy"].join(" ")).join("\n")||"None listed"),
  "RECENT OBSERVATIONS · Patient history\n"+(d.vitals.map(pairs).join("\n")||"No readings available"),
  ...(d.maternity.length?["MATERNITY · Latest recorded panel per pregnancy and subject · Review episode before use",...d.maternity.map(pairs)]:[]),
  "INVESTIGATIONS · Patient history\n"+(d.investigations.map(o=>o.fields.Investigation+" · "+o.state+" · "+time(o.events[0].created)+(o.state==="Verified"?"\n"+result31(o):"")).join("\n")||"None submitted"),
  "DOCTOR · Current stay\n"+(docs.map(line).join("\n\n")||"No entries"),
  "NURSING · Latest signed entry of each type this stay\n"+(notes.filter((n,i)=>n.kind!=="Kardex"&&notes.findIndex(o=>o.kind===n.kind)===i).map(line).join("\n\n")||"No other entries"),
  "STATION · Recent notes and activities\n"+d.events.slice(0,8).map(e=>time(e.created)+" · "+e.kind+" · "+e.body).join("\n")
 ].join("\n\n")
}
export function WardPrint({rows,day,shift}:{rows:Target[];day:string;shift:string}){
 const [error,fail]=useState("")
 return <><button type="button" disabled={!rows.length} onClick={async()=>{
  fail("")
  try{const charts=await Promise.all(rows.map(read));printReport("Ward Kardex",charts.map(d=>summary(d,day,shift)))}
  catch{fail("Print unavailable. Refresh the station and allow pop-ups.")}
 }}>Print ward Kardex</button>{error&&<p role="alert">{error}</p>}</>
}
const repeat:Fields={Complaints:"Complaint and duration",Medicines:"Medicine, dose, route, frequency and last dose",Allergies:"Agent, reaction and severity"}
function Field({label,value,set}:{label:string;value:string;set:(s:string)=>void}){
 if(label==="Plan status"||label==="Priority")return <label>{label}<select value={value} onChange={e=>set(e.target.value)}><option value="">Choose</option>{(label==="Priority"?["High","Medium","Low"]:["Active","Review due","Completed","Discontinued"]).map(x=><option key={x}>{x}</option>)}</select></label>
 if(label==="Tooth or site")return <label>Tooth or site<input list="teeth37" value={value} onChange={e=>set(e.target.value)}/><datalist id="teeth37">{[1,2,3,4,5,6,7,8].flatMap(q=>Array.from({length:q<5?8:5},(_,i)=><option key={q*10+i+1} value={q*10+i+1}/>))}</datalist></label>
 if(label==="Observed EAT")return <label>Observed EAT<input type="datetime-local" step="1" value={value} onChange={e=>set(e.target.value)}/></label>
 if(label==="Include in balance"||label==="Glucose unit")return <label>{label}<select value={value} onChange={e=>set(e.target.value)}><option value="">Choose</option>{(label==="Glucose unit"?["mmol/L","mg/dL"]:["Yes","No"]).map(v=><option key={v}>{v}</option>)}</select></label>
 if(label==="Glucose"||label.endsWith("(mL)")||label.endsWith("(%)")||label==="Flow (L/min)")return <label>{label}<input type="number" min="0" step="0.01" value={value} onChange={e=>set(e.target.value)}/></label>
 const options=label.startsWith("Symptoms ·")?["Present","Denied","Unknown","Not assessed"]:label.startsWith("Exam ·")?["Normal","Abnormal","Unknown","Not assessed"]:label==="Allergy status"?["Reported","None reported","Unknown","Not assessed"]:null
 if(options){
 const [state,...rest]=value.split("\n")
 return <div><label>{label}<select value={state} onChange={e=>set([e.target.value,...rest].join("\n"))}><option value="">Select finding</option>{options.map(o=><option key={o}>{o}</option>)}</select></label>
 <textarea aria-label={label+" details"} placeholder="Additional findings" value={rest.join("\n")} onChange={e=>set((state||"Unknown")+"\n"+e.target.value)}/></div>
 }
 if(repeat[label]){
 const lines=value.split("\n")
 return <div><b>{label}</b>{lines.map((v,i)=><input key={i} aria-label={label+" "+(i+1)} placeholder={repeat[label]} value={v} onChange={e=>{lines[i]=e.target.value;set(lines.join("\n"))}}/>)}<button type="button" onClick={()=>set(value+"\n")}>+ Add another</button></div>
 }
 return <label>{label}<textarea rows={2} maxLength={6000} value={value} onChange={e=>set(e.target.value)}/></label>
}
export default function Assessment({id,movement=0,day="",shift=""}:{id:string;movement?:number;day?:string;shift?:string}){
 const [open,toggle]=useState(false)
 return <div className="chart28"><button type="button" className="accent28" onClick={()=>toggle(!open)} aria-expanded={open}>{open?"Hide nursing record":movement?"Nursing assessment & Kardex":"Nursing record"}</button>
 <div hidden={!open}>{(open||undefined)&&<Panel id={id} movement={movement} day={day} shift={shift}/>}</div></div>
}
export function Panel({id,movement,day,shift}:{id:string;movement:number;day:string;shift:string}){
 const [selected29,select29]=useState("Fluid intake")
 const [data,set]=useState<Chart>(),[error,fail]=useState(""),[tab,show]=useState(movement?"Kardex":"History"),[kind,pick]=useState("Admission"),[base,amend]=useState<Note>(),[fields,update]=useState<Fields>({}),[busy,lock]=useState(false),[rev,bump]=useState(0),[msg,tell]=useState("")
 const retry=useRef({body:"",key:""})
 useEffect(()=>{let alive=true;read({patient_id:id,movement}).then(d=>{if(alive)set(d)}).catch(()=>{if(alive)fail("Record unavailable or patient moved. Refresh the station.")});return ()=>{alive=false}},[id,movement,rev])
 if(!data)return <p>{error||"Loading nursing record…"}</p>
 const d=data
 const form=d.forms[kind]
 const board=summary(d,day,shift)
 const latest=current(d.entries)
 const entries29=latest.filter(n=>n.signed&&n.movement>=d.admission&&n.kind===selected29&&n.day===day&&n.shift===shift).sort((a,b)=>b.fields["Observed EAT"].localeCompare(a.fields["Observed EAT"]))
 function switchTo(t:string,n?:Note){
  if(tab==="Write"&&Object.keys(fields).length&&!window.confirm("Discard unsaved changes? Save a draft first to keep them."))return
  if(n&&d.charts.includes(n.kind))select29(n.kind);amend(n);pick(n?.kind||"Admission");update(n?.fields||{});show(t);fail("");tell("")
 }
 function print(title:string,text:string){try{printReport(title,[text])}catch{fail("Allow pop-ups to print.")}}
 return <div>
 <h3>{d.label} · {identity(d)}</h3>
 <small>Simulation only · {movement?day+" "+shift+" shift":"Read-only review"} · Save a draft before closing or switching patients.</small>
 {movement>0&&<Notice31 id={id} role="Nurse" review={tab==="Write"||busy?undefined:()=>{show("Kardex");set(undefined);bump(v=>v+1)}}/>}
 {movement>0&&tab!=="Write"&&!busy&&current(d.doctors).filter(n=>n.kind==="Blood bank"&&n.fields.Status==="Issued").map(n=><button type="button" key={n.id} hidden data-quick={"blood46-"+n.fields["Unit reference"]} onClick={()=>{const k="Blood transfusion";switchTo("Write");pick(k);select29(k);update({...chartDefaults(k),Product:n.fields.Product,"Unit reference":n.fields["Unit reference"]})}}/>)}
 {movement>0&&tab!=="Write"&&!busy&&["Care plan","Fluid intake","Fluid output","Feeding and nutrition"].filter(k=>d.forms[k]).map(k=><button type="button" hidden key={k} data-quick={k} onClick={()=>{switchTo("Write");pick(k);if(d.charts.includes(k)){select29(k);update(chartDefaults(k))}}}/>)}
 {movement>0&&tab!=="Write"&&!busy&&d.specialty&&<button type="button" hidden data-quick="special37" onClick={()=>{const k=d.specialty!.name+" review";switchTo("Write");pick(k);select29(k);update(chartDefaults(k))}}/>}
 {movement>0&&tab!=="Write"&&!busy&&<button type="button" hidden data-quick="nursing" onClick={()=>{switchTo("Write");pick("Progress")}}/>}
 <div className="tabs28">{(movement?["Kardex","Write","Charts","History"]:["History"]).map(t=><button type="button" key={t} disabled={busy} aria-pressed={t===tab} onClick={()=>switchTo(t)}>{t==="Write"?"New assessment":t}</button>)}
 {tab!=="Write"&&<button type="button" onClick={()=>{set(undefined);bump(v=>v+1)}}>Refresh record</button>}</div>
 {msg&&<p role="status">{msg}</p>}
 {tab==="Charts"?<>
 <h3>Fluid balance · {day}</h3>
 <div className="text28"><b>{shift} shift</b>{totals29(d,day,shift)}<b>07:00 to 07:00 EAT</b>{totals29(d,day,"")}</div>
 <small>Current stay only. Totals include signed volumes marked Yes. Missing entries can make the balance incomplete. Count each volume once.</small>
 <label>Chart<select value={selected29} onChange={e=>select29(e.target.value)}>{d.charts.map(k=><option key={k}>{k}</option>)}</select></label>
 <button type="button" className="accent28" onClick={()=>{switchTo("Write");pick(selected29);update(chartDefaults(selected29))}}>Record entry</button>
 <button type="button" onClick={()=>print(selected29,[identity(d),day+" · "+shift,totals29(d,day,shift),...entries29.map(line)].join("\n\n"))}>Print shift chart</button>
 <h3>{selected29} · {entries29.length} signed</h3>
 {!entries29.length&&<p>No signed entries on this chart for this shift.</p>}
 {entries29.map(n=><article key={n.id}><div className="text28">{line(n)}</div>{n.movement===movement&&<button type="button" onClick={()=>switchTo("Write",n)}>Amend entry</button>}</article>)}
 <small>Previous shifts, drafts and superseded entries are in History.</small>
 </>:tab==="Kardex"?<>

 <button type="button" onClick={()=>print("Individual Kardex",board)}>Print patient Kardex</button>
 <button type="button" onClick={()=>{switchTo("Write");pick("Kardex")}}>New Kardex entry</button>
 <div className="text28">{board}</div></>:tab==="History"?<>
 {!d.entries.length&&<p>No assessments recorded.</p>}
 {d.entries.map(n=>{
 const valid=latest.includes(n)
 return <article key={n.id}><b>{valid?n.signed?"Signed":"Draft":"Superseded"} · {n.movement<d.admission?"Earlier stay":n.movement===d.movement?"Current location":"Before transfer"}</b>
 <div className="text28">{line(n)}</div>
 {movement>0&&valid&&movement===n.movement&&d.forms[n.kind]&&<button type="button" onClick={()=>switchTo("Write",n)}>{n.signed?"Amend":"Resume draft"}</button>}
 <button type="button" onClick={()=>print((valid?"":"Superseded · ")+(n.signed?"Signed":"Draft"),identity(d)+"\n"+line(n))}>Print entry</button>
 </article>})}</>:<>
 <details><summary>Registration and previous entries</summary><div className="text28">{board}</div>{latest.filter(n=>n.signed).map(n=><div key={n.id} className="text28">{line(n)}</div>)}</details>
 <form onSubmit={async e=>{
  e.preventDefault()
  if(busy)return
  const f=new FormData(e.currentTarget),readValue=(k:string)=>String(f.get(k)||"").trim()
  const signed=((e.nativeEvent as SubmitEvent).submitter as HTMLButtonElement)?.value==="sign"
  if(signed&&!f.has("confirm")){fail("Confirm patient and findings before signing.");return}
  const chart=d.charts.includes(kind)
  const body=JSON.stringify({author:readValue("author"),amends:base?.id||null,reason:readValue("reason")||null,kind,fields:Object.fromEntries(Object.entries(fields).filter(([,v])=>v.trim())),movement,day:chart&&base?base.day:day,shift:chart&&base?base.shift:shift,signed,template:d.template,version:d.version,simulation_only:true})
  if(retry.current.body!==body)retry.current={body,key:crypto.randomUUID()}
  lock(true);fail("")
  try{
   const r=await fetch("/api/hospital/assessments/"+id,{method:"POST",headers:{"Content-Type":"application/json","X-Ward-Key":readValue("key"),"Idempotency-Key":retry.current.key},body})
   const result=await r.json()
   if(!r.ok){fail(typeof result.detail==="string"?result.detail:"Review date, fields and name.");return}
   if(result.id!==retry.current.key||result.patient_id!==id)throw Error()
   tell(signed?"Signed assessment saved":"Draft saved");show(chart&&signed&&(!base||(base.day===day&&base.shift===shift))?"Charts":"History");update({});set(undefined);bump(v=>v+1)
  }catch{fail("Save unconfirmed. Retry unchanged or check history.")}finally{lock(false)}
 }}>
 <fieldset disabled={busy}>
 <label>Documentation type<select value={kind} disabled={!!base} onChange={e=>{if(!Object.keys(fields).length||window.confirm("Discard unsaved findings?")){pick(e.target.value);update({})}}}>{Object.keys(d.forms).filter(t=>d.charts.includes(kind)?t===kind:!d.charts.includes(t)).map(t=><option key={t}>{t}</option>)}</select></label>
 {kind==="Blood transfusion"&&<small>Use the issued simulation product and reference. Amend the existing entry in History for further documentation. Count volumes once.</small>}
 {kind==="Care plan"&&<small>Enter nursing diagnosis, goals and interventions to sign. Use History → Amend to update a plan.</small>}
 {d.charts.includes(kind)&&<small>{base?.day||day} · {base?.shift||shift} · Nairobi time. Count a measured volume once only. No automatic transfer to other observation charts.</small>}
 <small>Record findings only. Enter structured readings and medication changes in their original charts. A discharge assessment does not close the stay.</small>
 {Object.entries(form).map(([group,list],i)=>{
 const names=list.split(";"),filled=names.filter(k=>fields[k]?.trim()).length
 return <details key={kind+group} open={i===0}><summary>{group} · {filled}/{names.length}</summary>
 {names.map(k=><Field key={k} label={k} value={fields[k]||""} set={v=>update({...fields,[k]:v})}/>)}</details>})}
 {base&&<label>Reason for revision of #{base.seq}<input name="reason" maxLength={500} required/></label>}
 <label>Recording nurse<input name="author" maxLength={100} required/></label>
 <label>Nurse training key<input type="password" name="key" autoComplete="off" required/></label>
 <label><input type="checkbox" name="confirm"/> Patient and documented findings verified</label>
 {!base?.signed&&<button type="submit" value="draft">Save draft</button>}
 <button type="submit" className="accent28" value="sign">Sign assessment</button>
 </fieldset></form></>}
 {error&&<p role="alert">{error}</p>}
 </div>
}
