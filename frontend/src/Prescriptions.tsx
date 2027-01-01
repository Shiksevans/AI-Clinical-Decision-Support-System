import {Coverage,hint,useStock} from "./Stock50"
import {useState,useEffect,useRef} from "react"
type Course={dose_unit?:string;bd_second?:string;daily_first?:string;form?:string;duration?:number;agent:string;route:string;quantity:number;count:number;hours:number;first:string;series:string;state:string;pending:string[];change:string;actor:string;ack:string|null}
type Event={id:string;action:string;reason:string;created:string;actor:string;movement:number;detail:{before?:Course;after?:Course;reviewed?:Course[]}}
type Chart={version:number;revision:number;courses:Course[];events:Event[]}
const when=(s:string)=>new Date(s).toLocaleString("en-GB",{timeZone:"Africa/Nairobi",dateStyle:"medium",timeStyle:"short"})
import {products} from "./Products50"
function MedicineFields({old,stock}:{old?:Course;stock:ReturnType<typeof useStock>}){
  const [group,setGroup]=useState("")
  const [term,search]=useState("")
  const [choice,pick]=useState(old?.agent||"")
  const matches=Object.entries(products).filter(([k])=>!group||group===k).flatMap(([,names])=>names).filter(m=>m.toLowerCase().includes(term.trim().toLowerCase())).sort()
  const cef=choice==="Ceftriaxone"
  const previous=choice===old?.agent?old:undefined
  return <>
    <label>Medication class<select value={group} onChange={e=>{setGroup(e.target.value);search("");pick("")}}><option value="">All classes</option>{Object.keys(products).map(k=><option key={k}>{k}</option>)}</select></label>
    <label>Search by generic name<input type="search" placeholder="Type a medicine name" value={term} onChange={e=>{search(e.target.value);pick("")}}/></label>
    <label>Medicine<select name="agent" value={choice} onChange={e=>pick(e.target.value)} required><option value="">{matches.length?"Select medicine":"No matching medicines"}</option>{matches.map(m=><option key={m} value={m}>{m} · {hint(stock,m)}</option>)}</select></label>
    <label>Product form<select key={"form"+choice} name="form" required defaultValue={previous?.form||""}><option value="">Select form</option>{[...new Set([...(cef?["Injection"]:["Tablet","Capsule","Injection","Solution","Suspension","Inhaler","Cream"]),...(previous?.form?[previous.form]:[])])].map(n=><option key={n}>{n}</option>)}</select></label>
    <label>Amount per dose<input key={"qty"+choice} name="quantity" type="number" min={1} max={999} step={1} defaultValue={previous?.quantity} required/></label>
    <label>Dose unit<select name="dose_unit" key={"unit"+choice} defaultValue={previous?.dose_unit||""} required><option value="">Choose unit</option>{(choice.startsWith("Demo ")?["demo units"]:cef?["mg","g"]:["mg","g","micrograms","mL","units"]).map(n=><option key={n}>{n}</option>)}</select></label>
    <label>Route<select key={"route"+choice} name="route" defaultValue={previous?.route||""} required><option value="">Choose route</option>{[...new Set([...(cef?["IV","IM"]:["Oral","IV","IM","Subcutaneous","Inhaled","Topical","Rectal"]),...(previous?.route?[previous.route]:[])])].map(n=><option key={n}>{n}</option>)}</select></label>
  </>
}

const summary=(c:Course)=>c.agent+" · "+(c.form||"Unspecified form")+" · "+(c.bd_second?(c.duration||0)/24+" days · ":c.duration?c.duration+" h duration · ":"")+c.quantity+" "+(c.dose_unit||"demo units")+" · "+c.route+" · "+(c.bd_second?"BD · twice daily at "+c.daily_first+" and "+c.bd_second:c.count===1?"Once":c.count+" slots every "+c.hours+" h")+" from "+when(c.first)+" EAT"
const verbs:Record<string,string>={prescribe:"New order",modify:"Modify medication",hold:"Hold",resume:"Resume",discontinue:"Discontinue",renew:"Renew",acknowledge:"Acknowledge",reconcile:"Reconcile list"}
export function RxLog({events}:{events:Event[]}){
  return <details><summary>Prescription audit · {events.length} entries</summary>{events.map(e=>
    <article key={e.id}><b>{verbs[e.action]} · {e.actor}</b><small>Effective {when(e.created)} EAT · Movement {e.movement}</small>
      {e.detail.before&&<p>Prior · {summary(e.detail.before)} · {e.detail.before.state}</p>}
      {e.detail.after&&<p>Recorded · {summary(e.detail.after)} · {e.detail.after.state}</p>}
      {e.detail.reviewed?.map(c=><p key={c.series}>{summary(c)} · {c.state}</p>)}
      <p>{e.reason}</p></article>)}</details>
}
type Props={id:string;movement:number;version:number;label:string;reload:()=>void;enabled:boolean}
export default function Prescriptions({id,movement,version,label,reload,enabled}:Props){
  const [freq,frequency]=useState("once")
  const repeat=freq==="repeat",bd=freq==="bd"
  const [data,set]=useState<Chart>()
  const [edit,form]=useState<{action:string;c?:Course}>()
  const stock=useStock(!!edit)
  const form50=useRef<HTMLFormElement>(null)
  const [fields50,change50]=useState<Record<string,string>>({})
  const [rev50,trigger50]=useState(0)
  useEffect(()=>{
    if(!edit||!form50.current)return
    const f:Record<string,string>={}
    for(const el of Array.from(form50.current.elements)){
      if((el instanceof HTMLInputElement||el instanceof HTMLSelectElement)&&el.name)f[el.name]=el.value
    }
    if(["renew","resume"].includes(edit.action)&&edit.c)Object.assign(f,{agent:edit.c.agent,quantity:String(edit.c.quantity),form:edit.c.form||"Unspecified",dose_unit:edit.c.dose_unit||"demo units"})
    change50(f)
  },[edit,rev50])
  const [review,preview]=useState<{body:string;key:string;text:string}>()
  const [msg,fail]=useState("")
  const [busy,lock]=useState(false)
  const token=useRef<HTMLInputElement>(null)
  const sending=useRef(false)
  useEffect(()=>{
    const ac=new AbortController()
    fetch("/api/hospital/prescriptions/"+id,{cache:"no-store",signal:ac.signal}).then(async r=>{
      const d=await r.json()
      if(!r.ok||!d.simulation_only||d.patient_id!==id||d.version!==version)throw Error()
      if(!ac.signal.aborted)set(d)
    }).catch(()=>{if(!ac.signal.aborted)fail("Prescription list unavailable or changed. Refresh chart.")})
    return ()=>ac.abort()
  },[id,version])
  if(!data)return <p>{msg||"Loading prescriptions…"}</p>
  const a=edit?.action||"",old=edit?.c
  const schedule=["prescribe","modify","renew","resume"].includes(a)
  const drug=a==="prescribe"||a==="modify"
  function begin(action:string,c?:Course){frequency(c?.bd_second?"bd":c?.hours?"repeat":"once");preview(undefined);fail("");form({action,c})}
  async function save(){
    if(!review||sending.current)return
    sending.current=true;lock(true)
    try{
      const r=await fetch("/api/hospital/prescriptions",{method:"POST",headers:{"Content-Type":"application/json","Idempotency-Key":review.key,"X-Ward-Key":token.current?.value.trim()||""},body:review.body})
      const d=await r.json()
      if(!r.ok){fail(typeof d.detail==="string"?d.detail:"Check the prescription fields.");return}
      if(!d.simulation_only||d.id!==review.key)throw Error()
      reload()
    }catch{fail("Save unconfirmed. Retry unchanged or refresh before continuing.")}
    finally{lock(false);sending.current=false}
  }
  return <div className="rx26"><h4>Prescription management</h4>
    <small>Training only · No clinical validation or dose recommendations. Changes take effect on save. Dose slots use Nairobi time. Review reported allergies separately.</small>
    {!edit&&<><div className="wbuttons"><button disabled={!enabled} onClick={()=>begin("prescribe")}>New order</button><button disabled={!enabled} onClick={()=>begin("reconcile")}>Reconcile list</button></div>
    {data.courses.map(c=><article key={c.series}>
      <b>{c.state.toUpperCase()} · {c.agent} · {c.pending.length} outstanding</b>
      <p>{summary(c)}</p>
      <small>Latest · {verbs[c.change]||c.change} · {c.actor} · {c.ack?"Acknowledged by "+c.ack:c.change==="single order"?"Legacy slot":"Awaiting nurse acknowledgement"}</small>
      <div className="wbuttons">{[...(c.state==="active"?["modify","hold","renew","discontinue"]:c.state==="held"?["resume","discontinue"]:c.state==="finished"?["renew"]:[]),...(!c.ack&&c.change!=="single order"?["acknowledge"]:[])].map(action=><button key={action} disabled={!enabled} onClick={()=>begin(action,c)}>{verbs[action]}</button>)}</div>
    </article>)}</>}
    {edit&&<div className="wedit"><h3>{verbs[a]} · {label}</h3>
      {old&&<p>Current · {summary(old)} · {old.pending.length} outstanding · {old.state}</p>}
      {["modify","hold","discontinue"].includes(a)&&<p>All outstanding slots in this prescription will be cancelled immediately. Previously recorded outcomes are preserved.</p>}
      {a==="reconcile"&&<><p>Compare these entries with the simulated history and record discrepancies. Make any changes separately.</p>{data.courses.map(c=><p key={c.series}>{summary(c)} · {c.state}</p>)}</>}
      <form ref={form50} onChange={()=>trigger50(n=>n+1)} onSubmit={e=>{
        e.preventDefault()
        if(review||busy)return
        const f=new FormData(e.currentTarget)
        const read=(k:string)=>String(f.get(k)||"").trim()
        const hours=repeat?Number(read("hours")):0
        const duration=bd?Number(read("days"))*24:repeat?Number(read("duration"))*Number(read("period")):0
        const count=bd?duration/12:repeat?Math.ceil(duration/hours):1
        if(schedule&&(!Number.isFinite(count)||count>48||count<1)){fail("Choose a schedule of 1 to 48 doses.");return}
        if(schedule&&bd&&read("second")<=read("due").slice(11,16)){fail("Second time must be later on the same day.");return}
        const body={action:a,patient_id:id,series:old?.series,movement,version,revision:data.revision,reason:read("reason"),simulation_only:true,
          ...(drug?{agent:read("agent"),dose_unit:read("dose_unit"),form:read("form"),quantity:Number(read("quantity")),route:read("route")}:{ }),
          ...(schedule?{bd_second:bd?read("second"):undefined,first:read("due")+":00+03:00",count,hours,duration:duration||undefined}:{})}
        if(!body.reason||drug&&!body.route){fail("Check the reason and route.");return}
        fail("")
        preview({key:crypto.randomUUID(),body:JSON.stringify(body),text:[verbs[a],body.agent,body.form,body.duration&&(bd?body.duration/24+" days":body.duration+" h duration"),body.quantity&&body.quantity+" "+body.dose_unit,body.route,body.first&&when(body.first)+" EAT",body.bd_second?"BD · twice daily at "+read("due").slice(11,16)+" and "+body.bd_second+" EAT · "+count+" doses":body.count===1?"Once":body.count&&body.count+" slots every "+body.hours+" h",body.reason].filter(Boolean).join(" · ")})
      }}>
        <fieldset disabled={!!review||busy}>
          {drug&&<MedicineFields old={old} stock={stock}/>}
          {schedule&&<><label>First future slot · EAT<input name="due" type="datetime-local" required/></label>
          <label>Frequency<select name="frequency" value={freq} onChange={e=>frequency(e.target.value)}><option value="once">Once</option><option value="bd">BD · Twice daily</option><option value="repeat">Repeat at a set interval</option></select></label>
          {bd&&<><label>Second daily time · EAT<input type="time" name="second" defaultValue={old?.bd_second||""} required/></label>
          <label>Duration in days<input name="days" type="number" min={1} max={24} defaultValue={old?.bd_second&&old.duration?old.duration/24:""} required/></label>
          <small>Choose the first and second times on the same day. Both times repeat daily.</small></>}
          {repeat&&<><label>Every (hours)<input name="hours" type="number" min={1} max={720} defaultValue={old?.hours||""} required/></label>
          <label>Duration<input name="duration" type="number" min={1} max={34560} defaultValue={old?.duration||""} required/></label>
          <label>Duration unit<select name="period"><option value="1">Hours</option><option value="24">Days</option></select></label>
          <small>First dose included. End time excluded. Maximum 48 doses per entry.</small></>}
          </>}
          {schedule&&<Coverage f={fields50} s={stock}/> }
          <label>Reason or review findings<textarea required maxLength={1000} name="reason"/></label>
          <button>Review change</button>
        </fieldset>
      </form>
      {review&&<><p>{review.text}</p><label>{a==="acknowledge"?"Nurse":"Doctor"} training key<input type="password" autoComplete="off" ref={token}/></label>
        <button disabled={busy} onClick={()=>preview(undefined)}>Edit</button><button className="wa" disabled={busy} onClick={save}>Confirm change</button></>}
      <button disabled={busy} onClick={()=>{form(undefined);fail("")}}>Close</button>
      {msg&&<p role="alert">{msg}</p>}
    </div>}
    <RxLog events={data.events}/>
  </div>
}
