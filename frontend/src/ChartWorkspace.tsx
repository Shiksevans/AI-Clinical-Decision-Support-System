import Operations48 from "./Operations48"
import Flow42 from "./Flow42"
import Care38 from "./Care38"
import Admit38 from "./Admit38"
import Specialty37,{age37} from "./Specialty37"
import Monitor36 from "./Monitor36"
import {useEffect,useState,useRef,type ReactNode} from "react"
import {read} from "./Assessment"
import ProfileChart from "./ProfileChart"
import type {Person} from "./PatientProfile"
import "./ChartWorkspace.css"

type Chart=Awaited<ReturnType<typeof read>>
type Bed={code:string;label:string}
type Row={id:string;bed:string|null;alerts:number|null}
const labels=["Patient overview","Doctor’s workspace","Nursing assessment & Kardex","Laboratory results","Radiology reports","Medication chart","Vital signs","Clinical history","Discharge","Patient tools"]
const order=[0,1,2,5,3,4,6,7,8,9]
const stamp=(v:string)=>new Date(v).toLocaleString("en-GB",{timeZone:"Africa/Nairobi",dateStyle:"medium",timeStyle:"short"})+" EAT"
function readings(d?:Chart){
 return Object.entries(d?.vitals[0]||{}).filter(([k])=>k!=="recorded_at").map(([k,v])=>[k.replaceAll("_"," "),String(v)])
}
export default function ChartWorkspace({p,doctor,children,busy}:{p:Person;doctor:ReactNode;children:ReactNode;busy:boolean}){
 const [tab,pick]=useState(0),[visited,visit]=useState<number[]>([]),[tick,bump]=useState(0)
 const [chart,set]=useState<Chart>(),[last,sync]=useState(""),[problem,fail]=useState(false)
 const [ward,place]=useState(""),[alerts,count]=useState<number|null>(null)
 const body=useRef<HTMLDivElement>(null)
 const action36=useRef(0)
 function quick36(i:number,label:string){
  go(i)
  const ticket=action36.current
  function start(attempt:number){
   if(!body.current||ticket!==action36.current)return
   const buttons=Array.from(body.current.querySelectorAll<HTMLButtonElement>("button"))
   const button=buttons.find(b=>b.dataset.quick===label&&b.parentElement?.closest("[hidden]")==null||i===9&&b.offsetWidth>0&&/record (vital signs|observation)/i.test(b.textContent||""))
   if(button){button.click();return}
   if(attempt<45)setTimeout(()=>start(attempt+1),100)
  }
  setTimeout(()=>start(0),50)
 }
 function go(i:number){
  action36.current++
  if(busy)return
  if(body.current)body.current.scrollTop=0
  pick(i);visit(v=>v.includes(i)?v:[...v,i])
  if(i===0||i===8)bump(n=>n+1)
 }
 useEffect(()=>{
  let active=true,loading=false
  const ac=new AbortController()
  async function update(){
   if(loading||document.hidden)return
   loading=true
   try{
    const d=await read({patient_id:p.id,movement:0})
    if(!active)return
    if(d.mrn!==p.medical_record_number||!d.investigations.every(o=>o.patient_id===p.id))throw Error()
    set(d);place("");count(null);fail(false);sync(stamp(new Date().toISOString()))
    try{
     const r=await fetch("/api/hospital/wards",{cache:"no-store",signal:ac.signal})
     const census=await r.json()
     if(!active||!r.ok||!census.simulation_only)return
     const row=census.people.find((v:Row)=>v.id===p.id)
     if(row&&row.bed===d.bed){
      place(census.beds.find((v:Bed)=>v.code===d.bed)?.label||"")
      count(row.alerts??null)
     }
    }catch{/* Keep unavailable counts distinct from zero. */}
   }catch{if(active){fail(true);set(undefined);count(null);place("")}}
   finally{loading=false}
  }
  void update()
  const timer=window.setInterval(update,60000)
  document.addEventListener("visibilitychange",update)
  return ()=>{active=false;ac.abort();clearInterval(timer);document.removeEventListener("visibilitychange",update)}
 },[p.id,p.medical_record_number,tick])
 const d=chart
 const stay=d?.admitted?Math.max(0,Math.floor((Date.now()-Date.parse(d.admitted))/3600000)):0
 const location=d?.bed?[ward,d.bed].filter(Boolean).join(" · "):d?"No active admission":"Location unavailable"
 const facts=[
  ["Admission",d?.admitted?stamp(d.admitted):"—"],
  ["Time in care",d?.admitted?Math.floor(stay/24)+" d "+stay%24+" h":"—"],
  ["Open alerts",String(alerts??"Unavailable")],
  ["Reported allergies",d?.allergies||p.allergies||"Unknown"]]
 const verified=d?.investigations.filter(o=>o.state==="Verified")||[]
 const notes=d?[...d.doctors,...d.entries.filter(n=>n.signed)].sort((a,b)=>Date.parse(b.created)-Date.parse(a.created)):[]
 const discharge=notes.filter(n=>["Discharge","Discharge summary"].includes(n.kind))
 function print(){
  if(!d)return
  const w=window.open("","_blank")
  if(!w){alert("Allow pop-ups to print the summary.");return}
  const paper=w.document
  paper.title="WardLight simulation summary"
  paper.body.style.cssText="font:14px/1.55 Arial;color:#133147;padding:24px;white-space:pre-wrap;overflow-wrap:anywhere"
  function line(tag:string,text:string){const el=paper.createElement(tag);el.textContent=text;paper.body.append(el)}
  line("b","WARDLIGHT AI   /   SIMULATION ONLY   /   "+last)
  line("h1",p.full_name)
  line("p",[d.mrn,d.sex,d.dob,location].join(" · "))
  for(const [k,v] of facts)line("div",k+" · "+v)
  line("h2","Latest observations")
  line("p",d.vitals.length?[stamp(d.vitals[0].recorded_at),...readings(d).map(r=>r.join(" · "))].join("\n"):"No observations")
  line("h2","Verified investigations · All admissions")
  line("p",verified.map(o=>o.fields.Investigation+" · "+stamp(o.events[o.events.length-1].created)).join("\n")||"None")
  line("h2","Recent documentation · All admissions")
  for(const n of notes.slice(0,5))line("p",[stamp(n.created),n.kind,n.author].join(" · "))
  w.focus();w.print()
 }
 return <section className="chart35">
 <div className="identity35"><div><b>{p.full_name}</b> <small>Simulation only</small><small>{p.medical_record_number} · {p.sex} · {age37(p.date_of_birth,d?.specialty)} · {p.is_active?"Active":"Inactive"}</small></div>
 <div><b>{location}</b><small>Open alerts · {alerts??"Unavailable"} · Allergies · {d?.allergies||p.allergies||"Unknown"}</small></div>
 {d&&<div className="line35"><span>{d.admitted?"Since "+stamp(d.admitted)+" · "+Math.floor(stay/24)+" d "+stay%24+" h":"No admission time"}</span>
 <span>{d.vitals[0]?"Latest · "+stamp(d.vitals[0].recorded_at)+" · "+readings(d).map(r=>r.join(" ")).join(" · "):"No readings available"}</span></div>}</div>
 <div className="layout35">
 <nav aria-label="Patient chart">{order.map(i=><button type="button" key={i} disabled={busy} aria-pressed={i===tab} onClick={()=>go(i)}>{labels[i]}{(i===3||i===4)&&d&&<span>{verified.filter(o=>o.fields.Type===(i===3?"Laboratory":"Imaging")).length}</span>}</button>)}</nav>
 <div className="content35" ref={body}>
 {problem&&<p role="alert">Overview unavailable. <button onClick={()=>bump(n=>n+1)}>Retry</button></p>}
 {tab===0&&<>
 <div className="bar35"><h2>Patient overview</h2><button onClick={()=>bump(n=>n+1)}>Refresh</button><button disabled={!d} onClick={print}>Print summary</button></div>
 <small>Simulation only · {problem?"Update failed":last?"Updated "+last+" · Refreshes every minute":"Loading…"}</small>
 {d&&<>
 <div className="facts35">{facts.map(([k,v])=><div key={k}><small>{k}</small><b>{v}</b></div>)}</div>
 {!d.bed&&p.is_active&&<Admit38 key={p.id} id={p.id} mrn={p.medical_record_number} refresh={()=>bump(n=>n+1)}/>}
 <Operations48 pid={p.id} mrn={p.medical_record_number}/>
 <Flow42 chart={ref=>quick36(2,"blood46-"+ref)} key={p.id} id={p.id} mrn={p.medical_record_number} refresh={()=>bump(n=>n+1)}/>
 <Specialty37 d={d} go={go} record={()=>quick36(2,"special37")}/>
 <Care38 d={d} open={k=>quick36(2,k)}/>
 <div className="quick36">
 <button disabled={busy} onClick={()=>quick36(1,"clerk")}>Medical clerking & examination</button>
 <button disabled={busy} onClick={()=>quick36(9,"vital")}>Record vital signs</button>
 <button disabled={busy} onClick={()=>quick36(1,"rx")}>Prescribe medication</button>
 <button disabled={busy} onClick={()=>quick36(1,"request")}>Request investigation</button>
 <button disabled={busy} onClick={()=>quick36(1,"progress")}>Add doctor’s note</button>
 <button disabled={busy||!d.bed} onClick={()=>quick36(2,"nursing")}>Add nursing note</button>
 <button disabled={busy} onClick={()=>go(5)}>Medication administration</button>
 </div>
 <Monitor36 key={p.id+"-"+d.movement} id={p.id} identity={p.full_name+" · "+p.medical_record_number} movement={d.movement} bed={d.bed} tick={last}/>
 <div className="split35"><article><h3>Verified results</h3>{verified.slice(0,5).map(o=><button key={o.id} onClick={()=>go(o.fields.Type==="Laboratory"?3:4)}>{o.fields.Investigation} · {stamp(o.events[o.events.length-1].created)}</button>)}{!verified.length&&"No verified reports."}</article>
 <article><h3>Recent entries · All admissions</h3>{notes.slice(0,4).map(n=><p key={n.id}>{n.kind} · {n.author}<small>{stamp(n.created)}</small></p>)}<button onClick={()=>go(7)}>Clinical history</button></article></div>
 </>}</>}
 {visited.includes(1)&&<div hidden={tab!==1}>{doctor}</div>}
 {visited.includes(2)&&<div hidden={tab!==2}><ProfileChart id={p.id} section={0}/></div>}
 {tab>=3&&tab<=7&&<ProfileChart key={tab} id={p.id} section={tab-2}/>}
 {tab===8&&<article><h2>Discharge documentation</h2><p>All admissions · Bed discharge is managed in Wards &amp; Units.</p>
 <button onClick={()=>go(1)}>Doctor’s workspace → New entry → Discharge summary</button>
 <button onClick={()=>go(2)}>Nursing → New assessment → Discharge</button>
 {d&&!discharge.length&&<p>No discharge entries recorded.</p>}
 {discharge.map(n=><details key={n.id}><summary>{n.kind} · {stamp(n.created)} · {n.author} · #{n.seq}</summary>
 {n.amends&&<p>Revision of {n.amends}</p>}
 {Object.entries(n.fields).map(([k,v])=><p key={k}><b>{k}</b> · {String(v)}</p>)}</details>)}</article>}
 <div hidden={tab!==9}>{children}</div>
 </div></div></section>
}
