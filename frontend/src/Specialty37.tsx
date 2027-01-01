import {metric,normalize,Trends} from "./Care38"
import {useState,useRef,useEffect} from "react"
import type {read} from "./Assessment"
import "./Specialty37.css"
type Chart=Awaited<ReturnType<typeof read>>
type Point={label:string;at:string;value:string;unit:string}
export type Context37={name:string;asof:string;source:string|null;birth:string|null;observations:Point[]}
const day=86400000
const local=(ms:number)=>new Date(ms+10800000).toISOString().slice(0,10)
const stamp=(at:string)=>new Date(at).toLocaleString("en-GB",{dateStyle:"medium",timeStyle:"short",timeZone:"Africa/Nairobi"})
export function age37(dob:string,ctx?:Context37){
 const now=ctx?Date.parse(ctx.asof):Date.now()
 if(!Number.isFinite(now))return "Age unavailable"
 const today=local(now)
 const elapsed=ctx?.birth?now-Date.parse(ctx.birth):NaN
 if(elapsed>=0&&elapsed<day*2)return Math.floor(elapsed/3600000)+" h"
 if(elapsed>=0&&elapsed<day*28)return Math.floor(elapsed/day)+" d"
 if(!dob||dob>today)return "Age unavailable"
 const days=(Date.parse(today)-Date.parse(dob))/day
 if(!Number.isFinite(days))return "Age unavailable"
 if(days<31)return days+" d"
 const months=(+today.slice(0,4)- +dob.slice(0,4))*12+Number(today.slice(5,7))-Number(dob.slice(5,7))-Number(today.slice(8)<dob.slice(8))
 return months<24?months+" mo":Math.floor(months/12)+" y"
}
const examples:Record<string,string[]>={
 Newborn:["Birth weight (g)","Current weight (g)","Feeding","Temperature (C)","Jaundice observations"],
 Paediatric:["Weight (kg)","Height (cm)","Feeding","Development"],
 Labour:["Contractions","Membrane status","Labour progress","Partograph review"],
 Postnatal:["Lochia","Uterine tone","Vaginal bleeding","Feeding support"],
 Medical:["Current concerns","Pain observations","Glucose review","Care priorities"],
 "Critical care":["Ventilation","Oxygen support","Neurological observations","Fluid balance review"],
 Emergency:["Triage category","Presentation","Assessment","Reassessment"],
 Surgical:["Procedure","Wound assessment","Drains","Postoperative observations"],
 Recovery:["Anaesthesia","Airway","Consciousness","Recovery progress"],
 Dental:["Dental history","Tooth or site","Findings","Procedure"]
}
function series(points:Point[]){
 return points.filter(p=>["Current weight (g)","Weight (kg)","Neonatal weight","Weight","Birth weight","Birth weight (g)"].includes(p.label)&&["g","kg"].includes(p.unit)&&Number(p.value)>0)
 .map(p=>({t:Date.parse(p.at),v:Number(p.value)*(p.unit==="kg"?1000:1)})).sort((a,b)=>a.t-b.t)
}
function Weight({points}:{points:Point[]}){
 const list=series(points)
 if(!list.length)return null
 const min=Math.min(...list.map(p=>p.v)),max=Math.max(...list.map(p=>p.v))
 const dots=list.map(p=>({...p,x:72+580*(p.t-list[0].t)/(list[list.length-1].t-list[0].t||1),y:max===min?65:112-86*(p.v-min)/(max-min)}))
 return <div><b>Recorded weight · grams</b>
 {dots.length>1?<svg role="img" aria-label="Weight by observation date" viewBox="0 0 740 160">
 <path d="M72 26H652 M72 112H652" stroke="currentColor" opacity=".25"/>
 <polyline fill="none" stroke="#28b9a3" strokeWidth="3" points={dots.map(p=>p.x+","+p.y).join(" ")}/>
 {dots.map((p,i)=><circle key={i} cx={p.x} cy={p.y} fill="#20b8a0" r="5"><title>{stamp(new Date(p.t).toISOString())} · {p.v} g</title></circle>)}
 <text x="4" y="30">{max}</text>{min!==max&&<text x="4" y="115">{min}</text>}
 <text x="10" y="145">{stamp(new Date(dots[0].t).toISOString())}</text><text textAnchor="end" x="725" y="145">{stamp(new Date(dots[dots.length-1].t).toISOString())}</text></svg>:<p>One measurement · {dots[0].v} g</p>}
 </div>
}
function Samples({initial,close}:{initial:string;close:()=>void}){
 const ref=useRef<HTMLDialogElement>(null)
 const [name,set]=useState(initial)
 useEffect(()=>{const el=ref.current!;el.showModal();return ()=>el.close()},[])
 const points=(examples[name]||[]).map((label,i)=>({label,at:new Date(Date.now()-i*3600000).toISOString(),value:label==="Birth weight (g)"?"3140":label==="Current weight (g)"?"3150":label==="Weight (kg)"?"15.5":label==="Height (cm)"?"101":label==="Temperature (C)"?"36.8":label==="Tooth or site"?"24":"Practice entry "+(i+1),unit:label.endsWith("(g)")?"g":label.endsWith("(kg)")?"kg":""}))
 return <dialog ref={ref} className="sample36" onCancel={e=>{e.preventDefault();e.stopPropagation();close()}}>
 <div className="bar35"><b>Fictional case · No record changes</b><button onClick={close}>Close case</button></div>
 <label>Practice unit<select value={name} onChange={e=>set(e.target.value)}>{Object.keys(examples).map(k=><option key={k}>{k}</option>)}</select></label>
 <h3>{name} · Training case</h3>
 {points.map(p=><p key={p.label}>{p.label} · {p.value}</p>)}
 <Weight points={points}/></dialog>
}
export default function Specialty37({d,go,record}:{d:Chart;go:(i:number)=>void;record:()=>void}){
 const [sample,set]=useState(false)
 const context=d.specialty
 if(!context)return <p>Restart WardLight with the updated server to load specialty monitoring.</p>
 const name=context.name,kind=name+" review"
 const group=d.forms[kind]||{}
 const fields=Object.values(group).flatMap(s=>s.split(";")).filter(s=>s!=="Observed EAT")
 const old=new Set(d.entries.filter(n=>n.signed).map(n=>n.amends))
 const points=context.observations.slice()
 for(const n of d.entries){
  if(!n.signed||old.has(n.id)||n.kind!==kind)continue
  for(const [label,value] of Object.entries(n.fields)){
   if(label==="Observed EAT"||!value)continue
   points.push({label,value,at:n.fields["Observed EAT"]+"+03:00",unit:label.match(/\((g|kg|cm|C)\)$/)?.[1]||""})
  }
 }
 const maternal=name==="Labour"||name==="Postnatal"
 if(maternal)for(const m of d.maternity){
  points.push({label:[m.measurement,m.subject,m.identity,m.episode].join(" · "),at:m.time,value:m.value,unit:m.unit})
 }
 points.forEach((p,i)=>points[i]=normalize(p))
 points.sort((a,b)=>Date.parse(b.at)-Date.parse(a.at))
 const apgar=points.filter(p=>p.label.startsWith("Apgar"))
 const labels=Array.from(new Set([...points.map(p=>p.label),...fields.map(metric)])).filter(k=>k!=="Notes"&&!k.startsWith("Apgar"))
 function print(){if(!context)return
  const win=window.open("","_blank")
  if(!win){alert("Allow pop-ups to print.");return}
  const doc=win.document
  doc.title="Specialty review"
  doc.body.style.cssText="font:14px/1.5 Arial;color:#133447;padding:20px;overflow-wrap:anywhere"
  function line(tag:string,value:string){const el=doc.createElement(tag);el.textContent=value;doc.body.append(el)}
  line("b","WARDLIGHT AI · SIMULATION ONLY · EAT")
  line("h1",name+" monitoring")
  line("p",[d.name,d.mrn,d.bed||"No active admission",age37(d.dob,context)].join(" · "))
  line("p","Snapshot "+stamp(context.asof)+" · Available records across stays")
  if(context.birth)line("p","Birth · "+stamp(context.birth))
  for(const p of points)line("p",[stamp(p.at),p.label,p.value,p.unit].join(" "))
  win.focus();win.print()
 }
 return <article className="spec37">
 <div className="bar35"><h3>{name} monitoring</h3>
 <button onClick={()=>set(true)}>Practice cases</button><button disabled={!points.length} onClick={print}>Print specialty report</button></div>
 <small>{d.bed?d.label+" · "+d.bed:"Age-based view · No active admission"} · Latest available across stays · EAT</small>
 {context.birth&&<p>Birth · {stamp(context.birth)} EAT · {context.source}</p>}
 {sample&&<Samples initial={name} close={()=>set(false)}/>}
 <div className="specgrid37">{labels.map(k=>{
 const p=points.find(x=>x.label===k)
 return <div key={k}><small>{k}</small><b>{p?p.value+" "+(k.includes("(")?"":p.unit):"—"}</b><small>{p?stamp(p.at):"No entry"}</small></div>
 })}</div>
 {(name==="Newborn"||name==="Paediatric")&&<><Trends points={points} now={context.asof}/>
 {name==="Newborn"&&<p><b>Apgar history</b> · {apgar.map(p=>p.label+" · "+p.value+"/10").join(" | ")||"No linked scores"}</p>}</>}
 <div className="bar35">
 {d.bed&&d.admitted?<button className="record37" onClick={record}>Record {name.toLowerCase()} observation</button>:<span>Specialty recording requires an active admission or visit.</span>}
 <button onClick={()=>go(9)}>{maternal?"Patient tools → Maternity":name==="Paediatric"||name==="Newborn"?"Patient tools → Growth history":"Open patient tools"}</button>
 </div>
 <details><summary>Observation history ({points.length})</summary>
 {points.map((p,i)=><p key={i}>{stamp(p.at)} · {p.label} · {p.value} {p.unit}</p>)}</details>
 </article>
}
