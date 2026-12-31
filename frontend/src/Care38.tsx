import {useState} from "react"
import type {read} from "./Assessment"
type Chart=Awaited<ReturnType<typeof read>>
type Point={label:string;unit:string;value:string;at:string}
const stamp=(at:string)=>new Date(at).toLocaleString("en-GB",{timeZone:"Africa/Nairobi",dateStyle:"medium",timeStyle:"short"})
const aliases:Record<string,string>={"Current weight (g)":"Weight","Weight (kg)":"Weight","Neonatal weight":"Weight","Birth weight (g)":"Birth weight","Length (cm)":"Length","Recumbent length":"Length","Head circumference (cm)":"Head circumference","Height (cm)":"Height","Body temperature":"Temperature","Temperature (C)":"Temperature"}
export const metric=(s:string)=>aliases[s]||s
export function normalize(p:Point){
 const label=metric(p.label)
 const unit=["-","1","—"].includes(p.unit)?"":p.unit
 if(["Weight","Birth weight"].includes(label)&&unit==="kg"&&Number(p.value)>0)return {...p,label,value:String(Math.round(Number(p.value)*1e6)/1000),unit:"g"}
 return {...p,label,unit}
}
export function Trends({points,now}:{points:Point[];now:string}){
 const [choice,pick]=useState("Weight"),[days,range]=useState(0)
 const start=days?Date.parse(now)-days*86400000:0
 const keys=["Weight","Length","Head circumference","Height","Temperature","Heart rate","Respiratory rate","Oxygen saturation"]
 const list=points.filter(p=>p.label===choice&&Date.parse(p.at)>=start&&p.value.trim()&&Number.isFinite(Number(p.value))).reverse()
 const birth=points.find(p=>p.label==="Birth weight"&&p.unit==="g"&&Number(p.value)>0)
 const last=list.at(-1)
 const unit=last?.unit
 const data=list.filter(p=>p.unit===unit)
 const vals=data.map(p=>Number(p.value)),lo=Math.min(...vals),hi=Math.max(...vals)
 const first=data.length?Date.parse(data[0].at):0
 const dots=data.map((p,i)=>({p,x:80+550*(Date.parse(p.at)-first)/((last?Date.parse(last.at):0)-first||1),y:hi===lo?85:142-110*(vals[i]-lo)/(hi-lo)}))
 return <section className="care38"><div className="bar35"><h3>Growth & observations</h3>
 <select aria-label="Trend measurement" value={choice} onChange={e=>pick(e.target.value)}>{keys.map(k=><option key={k}>{k}</option>)}</select>
 <select aria-label="Trend window" value={days} onChange={e=>range(Number(e.target.value))}><option value={0}>All stays</option><option value={1}>24 hours</option><option value={7}>7 days</option><option value={30}>30 days</option></select></div>
 {last?<><b>{choice} · {last.value} {unit} · {stamp(last.at)} EAT</b>
 {choice==="Weight"&&<p>{birth&&unit==="g"&&Date.parse(last.at)>=Date.parse(birth.at)?"Change from documented birth weight ("+birth.value+" g) · "+((Number(last.value)/Number(birth.value)-1)*100).toFixed(1)+"%":"No comparable documented birth weight"}</p>}
 {dots.length>1?<svg viewBox="0 0 720 184" role="img" aria-label={choice+" over time"}>
 <path d="M80 32H630 M80 142H630" stroke="currentColor" opacity=".25"/>
 <polyline points={dots.map(d=>d.x+","+d.y).join(" ")} stroke="#2ac4ae" strokeWidth="3" fill="none"/>
 {dots.map(({p,x,y},i)=><circle key={i} cx={x} cy={y} r="5" fill="#2ac4ae"><title>{stamp(p.at)} · {p.value} {p.unit}</title></circle>)}
 <text x="0" y="36">{hi}</text><text x="0" y="144">{lo}</text>
 <text x="5" y="177">{stamp(data[0].at)}</text><text textAnchor="end" x="710" y="177">{stamp(last.at)}</text></svg>:<p>One reading in this unit. A second reading will show a trend.</p>}
 <details><summary>Readings in {unit||"unspecified units"} ({data.length})</summary>{data.map((p,i)=><p key={i}>{stamp(p.at)} · {p.value} {p.unit}</p>)}</details>
 {list.length!==data.length&&<small>Other units are listed separately in observation history.</small>}</>:<p>No numeric readings in this period.</p>}</section>
}
export default function Care38({d,open}:{d:Chart;open:(k:string)=>void}){
 const [hours,set]=useState(24)
 const now=Date.parse(d.specialty?.asof||new Date().toISOString())
 const rows=d.entries.filter(n=>n.signed&&n.movement>=d.admission&&!d.entries.some(o=>o.signed&&o.amends===n.id))
 const plans=rows.filter(n=>n.kind==="Care plan")
 const events=rows.filter(n=>{
 const t=Date.parse(n.fields["Observed EAT"]+"+03:00")
 return d.volumes[n.kind]&&t<=now&&t>=now-hours*3600000
 }).sort((a,b)=>b.fields["Observed EAT"].localeCompare(a.fields["Observed EAT"]))
 const total=(side:string)=>{
 const values=events.filter(n=>d.volumes[n.kind][0]===side&&n.fields["Include in balance"]==="Yes").map(n=>n.fields[d.volumes[n.kind][1]]).filter(v=>v?.trim()&&Number.isFinite(Number(v)))
 return values.length?values.reduce((s,v)=>s+Math.round(Number(v)*100),0):null
 }
 const a=total("in"),b=total("out")
 if(!d.admitted||!d.bed)return null
 return <article className="care38"><div className="bar35"><h3>Feeding & fluid balance · Current stay</h3><select aria-label="Balance window" value={hours} onChange={e=>set(Number(e.target.value))}>{[6,12,24,48].map(h=><option value={h} key={h}>{h} hours</option>)}</select></div>
 <small>Signed entries marked for inclusion · EAT · Count each volume once.</small>
 <div className="specgrid37">{[a,b,a===null||b===null?null:a-b].map((v,i)=><div key={i}>{["Intake","Output","Recorded balance"][i]}<b>{v===null?"—":v/100+" mL"}</b></div>)}</div>
 <div className="bar35">{["Fluid intake","Fluid output","Feeding and nutrition"].map(k=><button key={k} onClick={()=>open(k)}>Record {k.toLowerCase()}</button>)}</div>
 <details><summary>Feeding and fluid entries ({events.length})</summary>{events.map(n=><p key={n.id}>{Object.entries(n.fields).map(([k,v])=>k+" · "+v).join(" | ")}</p>)}</details>
 <div className="bar35"><h3>Nursing care plans · {plans.length} signed</h3><button onClick={()=>open("Care plan")}>New care plan</button></div>
 {plans.map(n=><details key={n.id}><summary>{n.fields["Plan status"]||"Status unspecified"} · {n.fields["Nursing diagnosis"]||"Care plan"} · {stamp(n.created)} EAT</summary>
 {Object.entries(n.fields).map(([k,v])=><p key={k}><b>{k}</b> · {v}</p>)}<small>{n.author} · Review or amend in Nursing → History</small></details>)}</article>
}
