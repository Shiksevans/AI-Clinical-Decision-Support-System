import { useEffect, useRef, useState, type FormEvent } from "react"
import "./DeliveryDashboard.css"

type Baby = { id:string; pregnancy_id:string; status:string; identifier_label:string; fetus_number:number }
type Props = { patientId:string; episodeId:string; babies:Baby[]; count:number|null; writable:boolean }
type Owner = { patient_id:string; pregnancy_id:string; simulation_only:boolean; id:string; recorded_by:string }
type Delivery = Owner & { status:"draft"|"in_progress"|"completed"; started_at:string|null; completed_at:string|null; facility:string|null }
type Outcome = Owner & { delivery_id:string; fetus_id:string; record_status:string; birth_order:number; birth_at:string|null; outcome_code:string|null; birth_weight_g:string|null; delivery_method_code:string|null }
type Snapshot = { delivery: Delivery|null; rows:Outcome[] }
type Action = { title:string; url:string; body:Record<string,unknown>; summary:string; key?:string }
const format = new Intl.DateTimeFormat("en-GB",{timeZone:"Africa/Nairobi",day:"numeric",month:"short",year:"numeric",hour:"2-digit",minute:"2-digit"})
const stamp = (s:string|null) => s ? format.format(new Date(s))+" EAT" : "—"
const today = () => new Date(Date.now()+10800000).toISOString().slice(0,16)
const label = (b:Baby) => b.identifier_label+" · Fetus "+b.fetus_number
const messages:Record<string,string> = {
  delivery_exists:"A delivery already exists. Refresh to open it.",
  inactive_pregnancy:"This pregnancy is no longer active.",
  invalid_birth_time:"Check the birth time against the delivery start and the current time.",
  unconfirmed_fetal_history:"Birth predates fetal registration. Check the identification date.",
  before_identification:"Birth predates the recorded fetal identification date.",
  birth_order_time_conflict:"Birth order conflicts with a recorded birth time.",
  outcomes_incomplete:"Each registered fetus needs an outcome.",
  order_already_recorded:"That birth order is already recorded. Refresh and check the outcomes.",
  fetus_already_recorded:"This fetus already has an outcome. Refresh to review it.",
  timestamp_conflict:"A different time was saved. Refresh to check it.",
}
async function request(url:string, options:RequestInit={}, allowEmpty=false) {
  const r=await fetch(url,{cache:"no-store",redirect:"error",...options})
  const data=await r.json().catch(()=>null)
  const code=data?.detail?.code
  if(allowEmpty && r.status===404 && code==="delivery_not_found") return null
  if(!r.ok || !data) throw new Error(messages[code] || (code ? String(code).replaceAll("_"," ") :
    r.status===422 ? "Check the required fields, values and timestamps." : "Request failed ("+r.status+"). Refresh to verify the saved state."))
  return data
}
function errorText(e:unknown) {
  return e instanceof Error ? e.message : "Unable to verify data. Refresh before retrying."
}

export default function DeliveryDashboard(props:Props) {
  const [open,setOpen]=useState(false)
  const [busy,setBusy]=useState(false)
  const [version,setVersion]=useState(0)
  const [notice,setNotice]=useState("")
  function refresh(message="") {
    setNotice(message)
    setVersion(n=>n+1)
  }
  return <section className="wl-del">
    <header><div><small>MATERNITY · SIMULATION</small><h4>Delivery &amp; birth outcomes</h4></div>
      <button type="button" disabled={busy} aria-expanded={open} onClick={()=>{setOpen(!open);setNotice("")}}>
        {open?"Close delivery":"Open delivery"}</button></header>
    {open && <Panel key={JSON.stringify([props.patientId,props.episodeId,version])} {...props}
      busy={busy} setBusy={setBusy} refresh={refresh} notice={notice}/>}
  </section>
}

function Panel({patientId,episodeId,babies,count,writable,busy,setBusy,refresh,notice}:Props & {
  busy:boolean; setBusy:(v:boolean)=>void; refresh:(message?:string)=>void; notice:string
}) {
  const base="/api/patients/"+encodeURIComponent(patientId)+"/pregnancies/"+encodeURIComponent(episodeId)+"/deliveries"
  const [snapshot,setSnapshot]=useState<Snapshot>()
  const [error,setError]=useState("")
  const [pending,setPending]=useState<Action>()
  const saving=useRef(false)
  const [initialTime]=useState(today)
  const formRef=useRef<HTMLFormElement>(null)
  const reviewRef=useRef<HTMLDivElement>(null)
  useEffect(()=>{
    const controller=new AbortController()
    const opts={signal:controller.signal}
    function owned(x:Owner) {
      return x && x.simulation_only===true && x.patient_id===patientId && x.pregnancy_id===episodeId && !!x.id
    }
    async function load() {
      const d:Delivery|null=await request(base+"/current",opts,true)
      if(!d) return {delivery:null,rows:[]}
      if(!owned(d)||!["draft","in_progress","completed"].includes(d.status)) throw new Error("Delivery identity or status could not be verified.")
      const list=await request(base+"/"+encodeURIComponent(d.id)+"/outcomes",opts)
      if(list.simulation_only!==true || list.delivery_id!==d.id || !Array.isArray(list.outcomes)
          || !list.outcomes.every((o:Outcome)=>owned(o)&&o.delivery_id===d.id&&o.record_status==="current"))
        throw new Error("Outcome ownership could not be verified.")
      return {delivery:d,rows:list.outcomes as Outcome[]}
    }
    load().then(s=>{if(!controller.signal.aborted)setSnapshot(s)})
      .catch(e=>{if(!controller.signal.aborted)setError(errorText(e))})
    return ()=>controller.abort()
  },[base,patientId,episodeId])
  useEffect(()=>{if(pending)reviewRef.current?.focus()},[pending])
  const d=snapshot?.delivery
  const rows=snapshot?.rows??[]
  const identities=babies.filter(b=>b.pregnancy_id===episodeId&&b.status!=="entered_in_error")
  const available=identities.filter(b=>b.status==="active"&&!rows.some(o=>o.fetus_id===b.id))
  const matched=!!count&&identities.length===count&&new Set(identities.map(b=>b.id)).size===count
  const orders=identities.map((_,i)=>i+1).filter(n=>!rows.some(o=>o.birth_order===n))
  const complete=matched&&rows.length===count&&identities.every(b=>rows.some(o=>o.fetus_id===b.id&&o.birth_at&&o.outcome_code))&&!orders.length
  const step=!d?0:d.status==="draft"?1:d.status==="completed"?4:complete?3:2
  const path=base+"/"+encodeURIComponent(d?.id??"")
  const steps=["Register","Start","Outcomes","Complete"]
  const titles=["Create draft","Start delivery","Record birth outcome","Complete delivery"]
  function review(event:FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if(pending||busy||!writable)return
    setError("")
    const fields=new FormData(event.currentTarget)
    const get=(name:string)=>String(fields.get(name)??"").trim()
    const by=get("by")
    const title=titles[step]
    if(step===0) {
      if(!by)return setError("Enter the recorder’s name.")
      return setPending({title,url:base,key:crypto.randomUUID(),summary:by+" · "+(get("facility")||"No facility specified"),
        body:{recorded_by:by,facility:get("facility")||null,notes:get("notes")||null}})
    }
    const at=get("time")+"+03:00"
    const ms=Date.parse(at)
    if(!Number.isFinite(ms)||ms>new Date().getTime())return setError("Choose a valid time up to now in EAT.")
    if(d?.started_at&&ms<Date.parse(d.started_at))return setError("This time precedes delivery start.")
    if(step===1)return setPending({title,url:path+"/start",summary:stamp(at),body:{started_at:at}})
    if(step===3){
      if(rows.some(o=>o.birth_at&&Date.parse(o.birth_at)>ms))return setError("Completion precedes a birth.")
      return setPending({title,url:path+"/complete",summary:stamp(at)+" · "+rows.length+" outcomes. This locks delivery documentation and leaves the pregnancy open.",body:{completed_at:at}})
    }
    const baby=available.find(b=>b.id===get("fetus"))
    const order=Number(get("order"))
    if(!baby||!orders.includes(order)||!by||!get("code"))return setError("Check the identity, birth order, outcome and recorder.")
    setPending({title,url:path+"/outcomes",key:crypto.randomUUID(),
      summary:[label(baby),"Birth #"+order,stamp(at),get("code"),get("method"),get("weight")&&get("weight")+" g",by].filter(Boolean).join(" · "),
      body:{fetus_id:baby.id,birth_order:order,birth_at:at,outcome_code:get("code"),delivery_method_code:get("method")||null,birth_weight_g:get("weight")||null,recorded_by:by,notes:get("notes")||null}})
  }
  async function save() {
    if(!pending||saving.current||!writable)return
    saving.current=true
    setBusy(true)
    setError("")
    try {
      const result=await request(pending.url,{method:"POST",body:JSON.stringify(pending.body),
        headers:{"Content-Type":"application/json",...(pending.key?{"Idempotency-Key":pending.key}:{})}})
      if(result.patient_id!==patientId||result.pregnancy_id!==episodeId||result.simulation_only!==true||
        (d&&(step===2?result.delivery_id:result.id)!==d.id)||
        (step===2&&(result.fetus_id!==pending.body.fetus_id||result.birth_order!==pending.body.birth_order)))throw new Error("Response identity mismatch. Refresh to verify.")
      refresh("Saved. "+pending.summary)
    } catch(e) {setError(errorText(e))}
    finally {saving.current=false;setBusy(false)}
  }
  const entry=step===0||step===2
  return <div className="wd-panel">
    <div className="wd-bar"><span>Simulation only · All times EAT</span>
      <button type="button" disabled={busy} onClick={()=>{if(!pending||window.confirm("Discard the pending review and reload?"))refresh()}}>Refresh</button></div>
    {notice&&<p role="status">{notice}</p>}
    {!snapshot&&!error&&<p role="status">Loading delivery…</p>}
    {snapshot&&<>
      <ol>{steps.map((name,i)=><li key={name} className={i<step?"done":i===step?"now":""} aria-current={i===step?"step":undefined}>
        <b>{i<step?"✓":i+1}</b>{name}</li>)}</ol>
      <div className="wd-bar"><strong>{["No delivery yet","Draft","In progress","Ready to complete","Completed"][step]}</strong>
        <span>{rows.length} / {count??"?"} outcomes</span></div>
      {d&&<div className="wd-meta">
        <span>Recorded by <b>{d.recorded_by}</b></span><span>Facility <b>{d.facility||"—"}</b></span>
        <span>Started <b>{stamp(d.started_at)}</b></span><span>Completed <b>{stamp(d.completed_at)}</b></span>
      </div>}
      {rows.map(o=>{
        const b=identities.find(b=>b.id===o.fetus_id)
        return <article key={o.id}><strong>Birth #{o.birth_order} · {b?label(b):"Check fetal identity"}</strong>
          <div>{stamp(o.birth_at)} · {o.outcome_code||"Outcome missing"}</div>
          <div>{o.delivery_method_code||"Method not recorded"} · {o.birth_weight_g?o.birth_weight_g+" g":"Weight not recorded"}</div>
          <small>Recorded by {o.recorded_by}</small></article>
      })}
      {!writable&&<p>Read-only episode</p>}
      {step===2&&!matched&&<p>Check the documented fetal count and registered identities below before recording outcomes.</p>}
      {step===2&&matched&&!available.length&&<p>Review the existing outcomes and fetal statuses before completion.</p>}
      {writable&&step<4&&(step!==2||(matched&&!!available.length&&!!orders.length))&&<>
        <form ref={formRef} onSubmit={review}>
          <fieldset disabled={busy||!!pending}>
            <legend>{titles[step]}</legend>
            {step===2&&<>
              <label>Fetal identity<select name="fetus" defaultValue="" required><option value="">Select fetus</option>
                {available.map(b=><option key={b.id} value={b.id}>{label(b)}</option>)}</select></label>
              <label>Birth order<select name="order" defaultValue="" required><option value="">Select order</option>
                {orders.map(n=><option key={n} value={n}>Birth #{n}</option>)}</select></label>
            </>}
            {step>0&&<label className="wd-all">{["","Start","Birth","Completion"][step]} time (EAT)
              <input type="datetime-local" name="time" defaultValue={initialTime} required/></label>}
            {step===2&&<>
              <label>Outcome code<input name="code" required maxLength={60}/></label>
              <label>Method code (optional)<input name="method" maxLength={60}/></label>
              <label>Birth weight (g, optional)<input name="weight" type="number" min="0.01" max="99999999.99" step="0.01"/></label>
            </>}
            {entry&&<label>Recorded by<input required name="by" maxLength={120}/></label>}
            {step===0&&<label>Facility (optional)<input name="facility" maxLength={160}/></label>}
            {entry&&<label className="wd-all">Notes (optional)<textarea name="notes" rows={2}/></label>}
            <button type="submit" className="wd-main wd-all">Review</button>
          </fieldset>
        </form>
        {pending&&<div tabIndex={-1} ref={reviewRef} className="wd-review">
          <strong>{pending.title}?</strong><p>{pending.summary}</p>
          <button type="button" disabled={busy} onClick={()=>{setPending(undefined);setError("");formRef.current?.scrollIntoView({block:"nearest"})}}>Edit</button>
          <button type="button" className="wd-main" disabled={busy} onClick={save}>{busy?"Saving…":"Confirm and save"}</button>
        </div>}
      </>}
    </>}
    {error&&<p role="alert">{error}</p>}
  </div>
}
