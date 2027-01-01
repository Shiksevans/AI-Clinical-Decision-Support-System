import {useState,useEffect} from "react"
import "./Stock50.css"
export type Lot={action:string;code:string;label:string;strength:string;unit:string;form:string;expiry:string;quantity:number;minimum:number;cents:number}
type Snapshot={lots:Lot[];today:string;version:number;at:string}
const cash=(c:number)=>"KES "+(c/100).toFixed(2)
const day=86400000
const left=(l:Lot,t:string)=>l.expiry?(Date.parse(l.expiry)-Date.parse(t))/day:Infinity
const usable=(l:Lot,t:string)=>left(l,t)>=0&&l.quantity>0
const product=(l:Lot)=>l.action==="Supply"?l.label:[l.label,l.form,Number(l.strength),l.unit].join(" · ")
const key=(l:Lot)=>JSON.stringify([l.action,l.label.toLowerCase(),l.form,Number(l.strength),l.unit])
export function useStock(active=true){
 const [snap,set]=useState<Snapshot>()
 useEffect(()=>{
 if(!active){set(undefined);return}
 let live=true,seq=0
 const refresh=async()=>{
 const n=++seq
 try{
 const r=await fetch("/api/hospital/stock50",{cache:"no-store",signal:AbortSignal.timeout(12000)})
 const data=await r.json()
 if(!r.ok||data.simulation_only!==true||!Array.isArray(data.lots)||!Number.isFinite(Date.parse(data.today)))throw Error()
 if(live&&seq===n)set({...data,at:new Date().toLocaleTimeString("en-GB",{timeZone:"Africa/Nairobi"})})
 }catch{if(live&&seq===n)set(undefined)}
 }
 void refresh()
 const timer=setInterval(refresh,30000)
 window.addEventListener("stock50",refresh);window.addEventListener("focus",refresh)
 return ()=>{live=false;clearInterval(timer);window.removeEventListener("stock50",refresh);window.removeEventListener("focus",refresh)}
 },[active])
 return snap
}
export function status(lots:Lot[],today:string){
 const ok=lots.filter(l=>usable(l,today))
 const qty=ok.reduce((s,l)=>s+l.quantity,0)
 const limit=Math.max(0,...lots.map(l=>l.minimum))
 return {qty,limit,label:!lots.length?"Stock unknown":!qty?lots.some(l=>l.quantity>0)?"Expired":"Out of stock":qty<=limit?"Low stock":"In stock"}
}
function matching(s:Snapshot,name:string){
 return s.lots.filter(l=>l.action==="Medicine"&&l.label.toLowerCase()===name.toLowerCase())
}
export function hint(s:Snapshot|undefined,name:string){
 if(!s)return "Stock unknown"
 const a=matching(s,name),v=status(a,s.today)
 return v.label+(v.qty?" · "+v.qty+" packs across forms":"")
}
type F=Record<string,string>
export function dates(f:F){
 const start=Date.parse(f.due+"+03:00")
 const bd=f.frequency==="bd",repeat=f.frequency==="repeat"
 const h=Number(f.hours)
 const count=bd?Number(f.days)*2:repeat?Math.ceil(Number(f.duration)*Number(f.period)/h):1
 if(!Number.isFinite(start)||!Number.isInteger(count)||count<1||count>48||repeat&&(!Number.isInteger(h)||h<1||h>720||!Number.isInteger(Number(f.duration)))||bd&&(!Number.isInteger(Number(f.days))||!f.second||f.second<=f.due.slice(11,16)))return []
 return Array.from({length:count},(_,i)=>new Date(start+10800000+(bd?Math.floor(i/2)*day:repeat?i*h*3600000:0)).toISOString().slice(0,10))
}
export function allocation(lots:Lot[],today:string,slots:string[]){
 const bins=lots.filter(l=>usable(l,today)).map(l=>({...l})).sort((a,b)=>a.expiry.localeCompare(b.expiry)||a.code.localeCompare(b.code))
 let covered=0,cost=0
 for(const date of slots){
 const l=bins.find(b=>b.quantity>0&&(!b.expiry||b.expiry>=date))
 if(l){covered++;cost+=l.cents;l.quantity--}
 }
 return {covered,cost}
}
export function Coverage({s,f}:{s?:Snapshot;f:F}){
 if(!f.agent)return null
 if(!s)return <p className="stock50">Stock unknown · Refresh the chart to retry.</p>
 const all=matching(s,f.agent)
 const exact=all.filter(l=>l.form===f.form&&Number(l.strength)===Number(f.quantity)&&l.unit===f.dose_unit)
 const ready=!!(f.form&&f.dose_unit&&Number(f.quantity)>0)
 const v=status(exact,s.today),slots=dates(f),plan=allocation(exact,s.today,slots)
 return <section className="stock50" aria-live="polite">
 <b>{f.agent} · {!all.length?"Stock unknown":!ready?"Choose form, quantity and dose unit":!exact.length?"No matching registered pack":v.label+" · "+v.qty+" usable packs"}</b>
 {ready&&slots.length>0&&<p>Required · {slots.length} prepacked doses {exact.length>0&&<> · Covered {plan.covered}/{slots.length} · {plan.covered===slots.length?"Estimated total "+cash(plan.cost):"Insufficient usable stock · Short by "+(slots.length-plan.covered)}</>}</p>}
 {ready&&!slots.length&&<p>Complete the schedule to check coverage.</p>}
 {exact.map(l=><p key={l.code}>{l.code} · {cash(l.cents)} per pack · {l.quantity} on hand · {left(l,s.today)<0?"Expired":"Expires"} {l.expiry}</p>)}
 {all.some(l=>!exact.includes(l)&&usable(l,s.today))&&<details><summary>{ready?"Other stocked packs for review":"Stocked packs"}</summary>
 {all.filter(l=>!exact.includes(l)&&usable(l,s.today)).map(l=><p key={l.code}>{product(l)} · {l.quantity} packs · {cash(l.cents)} each · {l.expiry}</p>)}</details>}
 <small>Checked {s.at} EAT · Earliest expiry first · No reservation or automatic substitution.</small>
 </section>
}
export function Board50({classes}:{classes:Record<string,string[]>}){
 const s=useStock()
 const [cat,choose]=useState("All categories"),[q,find]=useState(""),[filter,pick]=useState("All")
 if(!s)return <p>Availability unknown · Waiting for stock data.</p>
 const group=(l:Lot)=>l.action==="Supply"?"Supplies":Object.keys(classes).find(k=>classes[k].some(n=>n.toLowerCase()===l.label.toLowerCase()))||"Other medicines"
 const lots=s.lots.filter(l=>(cat==="All categories"||cat===group(l))&&(product(l)+" "+l.code).toLowerCase().includes(q.trim().toLowerCase()))
 const products=[...new Set(lots.map(key))].map(k=>{
 const rows=s.lots.filter(l=>key(l)===k)
 return {rows,title:product(rows[0]),...status(rows,s.today)}
 })
 const filters=["All","In stock","Low stock","Out of stock","Expired","≤30 days","≤60 days","≤90 days","Reorder"]
 function match(p:typeof products[number],f:string){
 if(f==="All")return true
 if(f==="Reorder")return p.qty<=p.limit
 if(f==="Expired")return p.rows.some(l=>l.quantity>0&&left(l,s!.today)<0)
 if(f.startsWith("≤"))return p.rows.some(l=>usable(l,s!.today)&&left(l,s!.today)<=parseInt(f.slice(1)))
 return p.label===f
 }
 const selected=products.filter(p=>match(p,filter))
 function print(){
 const win=window.open("","_blank")
 if(!win)return
 const pre=win.document.createElement("pre")
 pre.style.whiteSpace="pre-wrap"
 pre.textContent=["WardLight · Simulation only · "+filter+" · "+cat,s!.today+" · "+s!.at+" EAT",...selected.map(p=>p.title+" | "+p.label+" | usable "+p.qty+" | threshold "+p.limit+" | "+p.rows.map(l=>l.code+" × "+l.quantity+" "+l.expiry).join(", "))].join("\n")
 win.document.body.append(pre);win.focus();win.print()
 }
 return <section className="stock50"><h3>Availability & reordering</h3>
 <small>Checked {s.at} EAT · Registered products · Expiry filters include remaining batches even when other batches are usable.</small>
 <div className="filters50"><input placeholder="Product or batch" value={q} onChange={e=>find(e.target.value)}/>
 <select aria-label="Stock category" value={cat} onChange={e=>choose(e.target.value)}>{["All categories",...Object.keys(classes),"Other medicines","Supplies"].map(k=><option key={k}>{k}</option>)}</select>
 <button type="button" onClick={()=>window.dispatchEvent(new Event("stock50"))}>Check stock</button></div>
 <div className="filters50">{filters.map(f=><button type="button" key={f} aria-pressed={filter===f} onClick={()=>pick(f)}>{f} · {products.filter(p=>match(p,f)).length}</button>)}</div>
 <button type="button" disabled={!selected.length} onClick={print}>Print filtered list</button>
 <div className="rows50">{!selected.length&&<p>No matching registered products.</p>}{selected.map(p=><details key={key(p.rows[0])}><summary><b>{p.title}</b> · <span data-level={p.label}>{p.label}</span> · {p.qty} usable · Minimum {p.limit}</summary>
 {p.rows.map(l=><p key={l.code}>{l.code} · {l.quantity} on hand · {l.expiry?left(l,s.today)<0?"Expired "+l.expiry:"Expires "+l.expiry:"Expiry unspecified"}</p>)}</details>)}</div>
 <small>Reorder includes products at or below the highest registered batch threshold. No purchase orders are sent.</small></section>
}
