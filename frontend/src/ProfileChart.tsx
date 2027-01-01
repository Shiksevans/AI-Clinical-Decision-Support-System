import {useEffect,useState,useRef} from "react"
import {read,Panel} from "./Assessment"
import {Card30,Trends31} from "./Diagnostics"
import {MedHistory} from "./Medication"
import "./ProfileChart.css"

type Data=Awaited<ReturnType<typeof read>>
const sections=["Nursing assessment & Kardex","Laboratory results","Radiology reports","Medication chart","Vital signs","Clinical history"]
function shiftNow(){
 const d=new Date(Date.now()+10800000),h=d.getUTCHours()
 if(h<7)d.setUTCDate(d.getUTCDate()-1)
 return {day:d.toISOString().slice(0,10),shift:h<7||h>=23?"Night":h>=15?"Afternoon":"Morning"}
}
const eat=(v:string)=>new Date(v).toLocaleString("en-GB",{timeZone:"Africa/Nairobi"})+" EAT"
export default function ProfileChart({id,section}:{id:string;section:number}){
 const [tab,select]=useState(section),[rev,bump]=useState(0),[data,set]=useState<Data>(),[error,fail]=useState(false)
 const [shift,period]=useState(shiftNow)
 const panel=useRef<HTMLDivElement>(null)
 function open(next:number){
  if(panel.current?.querySelector('form')&&!window.confirm("Leave this nursing form? Unsaved changes will be lost. Cancel to save a draft first."))return
  period(shiftNow());set(undefined);fail(false);select(next);bump(n=>n+1)
 }
 useEffect(()=>{
  if(tab<0)return
  let active=true
  read({patient_id:id,movement:0}).then(d=>{
   if(!Array.isArray(d.investigations)||!d.investigations.every(o=>o.patient_id===id))throw Error()
   if(active)set(d)
  }).catch(()=>{if(active)fail(true)})
  return ()=>{active=false}
 },[id,tab,rev])
 const orders=(data?.investigations||[]).filter(o=>o.state==="Verified"&&o.fields.Type===(tab===1?"Laboratory":"Imaging")&&o.events.some(e=>e.action==="Verified"&&e.seq===o.version))
 const reload=()=>open(tab)
 const admitted=data?.bed&&data.admitted&&data.movement>0
 return <section className="profile34">
 {tab>=0&&<div ref={panel} className="pane34">
 <header><b>{sections[tab]}</b><button type="button" onClick={reload}>Refresh</button></header>
 {error?<p role="alert">Patient record unavailable. Refresh to retry.</p>:!data?<p>Loading patient chart…</p>:<>
 {tab===3?<><h4>Outstanding doses · Current admission</h4>
 {!data.meds.some(m=>m.kind==="order")&&<p>No outstanding doses listed.</p>}
 {data.meds.filter(m=>m.kind==="order").map((m,i)=><article key={i}><b>{m.agent}</b> · {m.quantity} {m.dose_unit} · {m.route}<p>{eat(m.due)} · {m.issue?"Dispensed":"Awaiting pharmacy"}</p></article>)}
 <MedHistory key={id+rev} id={id}/></>:tab===0?<div className="chart28">
 {!admitted&&<p>No active admission. Nursing history is read-only.</p>}
 <Panel key={id+":"+rev} id={id} movement={admitted?data.movement:0} {...shift}/>
 </div>:tab===1||tab===2?<>
 <p>{orders.length} verified · All admissions</p>
 {orders.length===0?<p>No verified reports in this department yet.</p>:<>
 {tab===1&&<Trends31 orders={orders}/>}
 {orders.map(o=><Card30 key={o.id} o={o} all={orders} doctor done={reload}/>)}</>}
 <small>To acknowledge results, open Nursing assessment &amp; Kardex or Doctor’s workspace.</small>
 </>:tab===4?<>
 <p>Latest three observations · Use Record vital signs in Patient tools to add an entry.</p>
 {!data.vitals.length&&<p>No readings available.</p>}
 {data.vitals.map((row,i)=><article key={i}><b>{eat(row.recorded_at)}</b>
 {Object.entries(row).filter(([k])=>k!=="recorded_at").map(([k,v])=><div key={k}>{k.replaceAll("_"," ")} · {String(v)}</div>)}</article>)}
 </>:<>
 <h4>Registration history</h4><p>{data.registered||"No history recorded."}</p>
 <h4>Reported allergies</h4><p>{data.allergies||"Unknown"}</p>
 <h4>Doctor and nursing entries · All admissions</h4>
 {[...data.doctors,...data.entries.filter(n=>n.signed)].sort((a,b)=>Date.parse(b.created)-Date.parse(a.created)).map(n=><details key={n.id}>
 <summary>{n.kind} · {eat(n.created)} · {n.author} · #{n.seq}</summary>
 <p>{n.bed} {n.amends?" · Revision of "+n.amends:""} {n.reason}</p>
 {Object.entries(n.fields).map(([k,v])=><p key={k}><b>{k}</b> · {String(v)}</p>)}</details>)}
 {!data.doctors.length&&!data.entries.some(n=>n.signed)&&<p>No doctor or signed nursing entries.</p>}
 </>}
 </>}
 </div>}
 </section>
}
