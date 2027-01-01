import {useState,useEffect,useRef} from "react"
import "./Monitor36.css"
type Point={at:string;key:string;unit:string;value:number|string;second?:number|null}
type Event36={at:string;group:string;title:string}
type Data={asof:string;simulation_only:boolean;patient_id:string;movement:number;bed:string|null;summary:Record<string,string>;points:Point[];tasks:{text:string;due:string}[];events:Event36[];meds:string[];pending:string[];truncated:boolean}
const names:Record<string,string>={bp:"Blood pressure",hr:"Heart rate",rr:"Respiratory rate",temp:"Temperature",spo:"Oxygen saturation",glucose:"Blood glucose",pain:"Pain score",loc:"Consciousness"}
const time=(t:string)=>new Date(t).toLocaleString("en-GB",{day:"2-digit",month:"short",hour:"2-digit",minute:"2-digit",timeZone:"Africa/Nairobi"})
const val=(p:Point)=>p.key==="bp"?p.value+"/"+(p.second??"—"):String(p.value)
const ms=3600000
function example():Data{
 const now=Date.now(),ago=(h:number)=>new Date(now-h*ms).toISOString()
 const points:Point[]=[]
 for(let i=0;i<42;i++){
  const at=ago(i<12?i*.5:6+(i-12)*5)
  const values=[119+i%9,76+i%12,16+i%4,(36.5+i%6/10).toFixed(1),98-i%3,91+i%11,i%5,"Alert"]
  Object.keys(names).forEach((key,j)=>points.push({at,key,unit:["mmHg","bpm","/min","°C","%","mg/dL","/10",""][j],value:values[j],second:j===0?75+i%7:null}))
 }
 return {simulation_only:true,patient_id:"training",movement:1,bed:"Demo",asof:ago(0),points,truncated:false,
 summary:{"Presenting complaint":"Example fatigue","Assessment":"Fictional monitoring exercise","Care priorities":"Practice shift handover"},
 meds:["Training product A · active"],pending:["Example panel · received"],tasks:[{text:"Practice handover",due:ago(-1)}],
 events:[{at:ago(0),group:"Observations",title:"Example vital signs recorded"},{at:ago(1),group:"Nursing",title:"Practice shift assessment"},{at:ago(2),group:"Investigation",title:"Example panel received"},{at:ago(7),group:"Movement",title:"Training admission"}]}
}
function Plot({rows,end,hours}:{rows:Point[];end:number;hours:number}){
 if(!rows.length)return <p>No readings in this window.</p>
 if(rows[0].key==="loc")return <p>Consciousness is recorded as text. See the time-stamped entries below.</p>
 const values=rows.flatMap(r=>r.second==null?[Number(r.value)]:[Number(r.value),Number(r.second)])
 if(!values.every(Number.isFinite))return <p>See reported values below.</p>
 const lo=Math.min(...values),hi=Math.max(...values),span=hi-lo||1
 const x=(t:string)=>58+704*(1-(end-Date.parse(t))/(hours*ms))
 const y=(v:number)=>165-130*((v-lo)/span+(hi===lo?.5:0))
 return <svg viewBox="0 0 820 213" role="img" aria-label={names[rows[0].key]+" by time in EAT"}>
 {(hi===lo?[hi]:[hi,(lo+hi)/2,lo]).map(v=><g key={v}><path d={"M58 "+y(v)+"h704"} stroke="currentColor" opacity=".15"/><text x="50" y={y(v)+5} textAnchor="end">{Number(v.toFixed(2))}</text></g>)}
 {[0,.5,1].map(f=><text key={f} x={58+704*f} y="201" textAnchor="middle">{time(new Date(end-hours*ms*(1-f)).toISOString())}</text>)}
 {[false,true].map(second=>{
 const pts=rows.filter(p=>!second||p.second!=null).map(p=>({p,x:x(p.at),y:y(Number(second?p.second:p.value))}))
 return <g key={String(second)} fill={second?"#e8a344":"#21bda6"}>
 {pts.map(({p,x,y},i)=><g key={i}>{i>0&&Date.parse(pts[i-1].p.at)-Date.parse(p.at)<=6*ms&&<line x1={pts[i-1].x} y1={pts[i-1].y} x2={x} y2={y} stroke={second?"#e8a344":"#21bda6"} strokeWidth="2"/>}<circle cx={x} cy={y} r="4"><title>{time(p.at)+" · "+val(p)+" "+p.unit}</title></circle></g>)}</g>
 })}
 </svg>
}
function Board({d,identity,demo}:{d:Data;identity:string;demo:boolean}){
 const [metric,pick]=useState("hr"),[hours,range]=useState(24),[filter,category]=useState("All"),[limit,more]=useState(12),[glucose,unit]=useState("")
 const end=Date.parse(d.asof)
 const list=d.points.slice().sort((a,b)=>Date.parse(b.at)-Date.parse(a.at))
 const units=[...new Set(list.filter(p=>p.key==="glucose").map(p=>p.unit))]
 const chosen=units.includes(glucose)?glucose:units[0]
 const series=(k:string)=>list.filter(r=>r.key===k&&(k!=="glucose"||r.unit===chosen))
 const rows=series(metric).filter(r=>Date.parse(r.at)>=end-hours*ms&&Date.parse(r.at)<=end)
 const plot=useRef<HTMLDivElement>(null)
 const events=d.events.filter(e=>filter==="All"||e.group===filter)
 function print(){
  const w=window.open("","_blank")
  if(!w){alert("Allow pop-ups to print.");return}
  const doc=w.document
  doc.title="Observation chart"
  doc.body.style.cssText="font:14px/1.6 Arial;color:#133447;padding:20px"
  const h=doc.createElement("h2")
  h.textContent="SIMULATION ONLY · "+identity+" · "+names[metric]
  const p=doc.createElement("p")
  p.textContent=hours+" hours through "+time(d.asof)+" EAT · "+(metric==="bp"?"Systolic / diastolic":"")
  doc.body.append(h,p)
  const svg=plot.current?.querySelector("svg")
  if(svg)doc.body.append(svg.cloneNode(true))
  const table=doc.createElement("table")
  table.style.width="100%"
  for(const r of rows){const tr=table.insertRow();tr.insertCell().textContent=time(r.at)+" EAT";tr.insertCell().textContent=val(r)+" "+r.unit}
  doc.body.append(table);w.focus();w.print()
 }
 return <>
 <div className="cards36">{Object.keys(names).map(k=>{
 const [p,q]=series(k)
 const delta=p&&q&&p.unit===q.unit&&k!=="loc"?Number(p.value)-Number(q.value):NaN
 const trend=Number.isFinite(delta)?delta===0?"→":delta>0?"↑":"↓":""
 return <button type="button" key={k} aria-pressed={metric===k} onClick={()=>{pick(k);if(k==="glucose")unit("")}}>
 <span>{names[k]}</span><b>{p?val(p):"—"} <small>{p?.unit}</small> {trend&&<em>{trend}{k==="bp"?" SYS":""}</em>}</b>
 <small>{p?time(p.at)+" EAT":"No reading in 7 days"}</small>
 <small>{q?"Previous "+val(q)+" · "+time(q.at):"No comparison"}</small></button>
 })}</div>
 <article><div className="bar35"><h3>{names[metric]} · {rows[0]?.unit||""}</h3>
 {metric==="glucose"&&units.length>1&&<select aria-label="Glucose unit" value={chosen} onChange={e=>unit(e.target.value)}>{units.map(u=><option key={u}>{u}</option>)}</select>}
 {[6,12,24,168].map(h=><button type="button" key={h} aria-pressed={h===hours} onClick={()=>range(h)}>{h===168?"7 days":h+"h"}</button>)}
 <button type="button" disabled={!rows.length} onClick={print}>Print chart</button></div>
 <small>East Africa Time · {rows.length} observations {metric==="bp"?" · Teal systolic / amber diastolic":""}</small>
 <div ref={plot} className="plot36"><Plot rows={rows} end={end} hours={hours}/></div>
 {!!rows.length&&<details><summary>View readings</summary><div className="list36">{rows.map((r,i)=><p key={i}>{time(r.at)} EAT · {val(r)} {r.unit}</p>)}</div></details>}
 </article>
 <div className="split35"><article><h3>Current stay · Latest documented fields</h3>
 {Object.entries(d.summary).map(([k,v])=><p key={k}><b>{k}</b><br/>{v}</p>)}{!Object.keys(d.summary).length&&"No matching signed or doctor entries."}</article>
 <article>{[["Medication courses",d.meds],["Pending investigations · All stays",d.pending],["Open nursing tasks",d.tasks.map(t=>time(t.due)+" EAT · "+t.text)]] .map(([k,items])=><div key={String(k)}><b>{k}</b><p>{(items as string[]).join(" • ")||"None listed"}</p></div>)}</article></div>
 <article><div className="bar35"><h3>Activity timeline</h3><select value={filter} aria-label="Activity type" onChange={e=>{category(e.target.value);more(12)}}>{["All",...new Set(d.events.map(e=>e.group))].map(g=><option key={g}>{g}</option>)}</select></div>
 <small>{demo?"Training example":"All stays · Vital sign events limited to 7 days · Current note versions"} · EAT</small>
 {events.slice(0,limit).map((e,i)=><div className="event36" key={i}><time>{time(e.at)}</time><b>{e.group}</b><span>{e.title}</span></div>)}
 {!events.length&&<p>No matching events.</p>}{events.length>limit&&<button onClick={()=>more(limit+24)}>Show more</button>}</article></>
}
export default function Monitor36({id,identity,movement,bed,tick}:{id:string;identity:string;movement:number;bed:string;tick:string}){
 const [data,set]=useState<Data>(),[error,fail]=useState(false),[demo,show]=useState<Data>()
 useEffect(()=>{
  const ac=new AbortController()
  fetch("/api/hospital/monitor/"+id,{cache:"no-store",signal:ac.signal}).then(async r=>{
   const d=await r.json()
   if(!r.ok||!d.simulation_only||d.patient_id!==id||d.movement!==movement||d.bed!==bed||!Array.isArray(d.points))throw Error()
   if(!ac.signal.aborted){set(d);fail(false)}
  }).catch(()=>{if(!ac.signal.aborted){fail(true);set(undefined)}})
  return ()=>ac.abort()
 },[id,tick,movement,bed])
 return <div className="monitor36">
 <div className="bar35"><h3>Patient monitoring</h3><button onClick={()=>show(example())}>Open fictional example</button></div>
 {demo&&<Example36 d={demo} close={()=>show(undefined)}/>}
 {error?<p role="alert">Monitoring unavailable or admission changed. Refresh the overview.</p>:data?<>{data.truncated&&<p>Limited to 5,000 recent vital sign records.</p>}<Board identity={identity} d={data} demo={false}/></>:<p>Loading observations…</p>}
 </div>
}
function Example36({d,close}:{d:Data;close:()=>void}){
 const ref=useRef<HTMLDialogElement>(null)
 useEffect(()=>{const el=ref.current!;el.showModal();return ()=>el.close()},[])
 return <dialog ref={ref} className="sample36" onCancel={e=>{e.preventDefault();e.stopPropagation();close()}}><div className="bar35"><b>Fictional example · Separate from patient records</b><button onClick={close}>Close example</button></div><Board identity="Fictional example" d={d} demo/></dialog>
}
