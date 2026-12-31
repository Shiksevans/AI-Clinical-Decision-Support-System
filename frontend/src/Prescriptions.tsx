import {useState,useEffect,useRef} from "react"
type Course={form?:string;duration?:number;agent:string;route:string;quantity:number;count:number;hours:number;first:string;series:string;state:string;pending:string[];change:string;actor:string;ack:string|null}
type Event={id:string;action:string;reason:string;created:string;actor:string;movement:number;detail:{before?:Course;after?:Course;reviewed?:Course[]}}
type Chart={version:number;revision:number;courses:Course[];events:Event[]}
const when=(s:string)=>new Date(s).toLocaleString("en-GB",{timeZone:"Africa/Nairobi",dateStyle:"medium",timeStyle:"short"})
const summary=(c:Course)=>c.agent+" · "+(c.form||"Unspecified form")+" · "+(c.duration?c.duration+" h duration · ":"")+c.quantity+" demo units · "+c.route+" · "+(c.count===1?"Once":c.count+" slots every "+c.hours+" h")+" from "+when(c.first)+" EAT"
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
  const [repeat,repeatSet]=useState(false)
  const [data,set]=useState<Chart>()
  const [edit,form]=useState<{action:string;c?:Course}>()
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
  function begin(action:string,c?:Course){repeatSet(!!c?.hours);preview(undefined);fail("");form({action,c})}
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
    <small>Simulation · Changes take effect on save. Dose slots use Nairobi time. Review reported allergies separately.</small>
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
      <form onSubmit={e=>{
        e.preventDefault()
        if(review||busy)return
        const f=new FormData(e.currentTarget)
        const read=(k:string)=>String(f.get(k)||"").trim()
        const hours=repeat?Number(read("hours")):0
        const duration=repeat?Number(read("duration"))*Number(read("period")):0
        const count=repeat?Math.ceil(duration/hours):1
        if(schedule&&(!Number.isFinite(count)||count>48||count<1)){fail("Choose a schedule of 1 to 48 doses.");return}
        const body={action:a,patient_id:id,series:old?.series,movement,version,revision:data.revision,reason:read("reason"),simulation_only:true,
          ...(drug?{agent:read("agent"),form:read("form"),quantity:Number(read("quantity")),route:read("route")}:{ }),
          ...(schedule?{first:read("due")+":00+03:00",count,hours,duration:duration||undefined}:{})}
        if(!body.reason||drug&&!body.route){fail("Check the reason and route.");return}
        fail("")
        preview({key:crypto.randomUUID(),body:JSON.stringify(body),text:[verbs[a],body.agent,body.form,body.duration&&body.duration+" h duration",body.quantity&&body.quantity+" demo units",body.route,body.first&&when(body.first)+" EAT",body.count===1?"Once":body.count&&body.count+" slots every "+body.hours+" h",body.reason].filter(Boolean).join(" · ")})
      }}>
        <fieldset disabled={!!review||busy}>
          {drug&&<><label>Fictional medication<select name="agent" required defaultValue={old?.agent||""}><option value="">Choose</option>{["Demo A","Demo B","Demo C","Demo D"].map(d=><option key={d}>{d}</option>)}</select></label>
          <label>Product form<input name="form" maxLength={50} defaultValue={old?.form||""} required placeholder="Simulated product type"/></label>
          <label>Dosage · demo units per dose<input name="quantity" type="number" min={1} max={999} defaultValue={old?.quantity} required/></label>
          <label>Route · simulation<input name="route" defaultValue={old?.route} maxLength={50} required/></label></>}
          {schedule&&<><label>First future slot · EAT<input name="due" type="datetime-local" required/></label>
          <label>Frequency<select value={repeat?"repeat":"once"} onChange={e=>repeatSet(e.target.value==="repeat")}><option value="once">Once</option><option value="repeat">Repeat at a set interval</option></select></label>
          {repeat&&<><label>Every (hours)<input name="hours" type="number" min={1} max={720} defaultValue={old?.hours||""} required/></label>
          <label>Duration<input name="duration" type="number" min={1} max={34560} defaultValue={old?.duration||""} required/></label>
          <label>Duration unit<select name="period"><option value="1">Hours</option><option value="24">Days</option></select></label>
          <small>First dose included. End time excluded. Maximum 48 doses per entry.</small></>}
          </>}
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
