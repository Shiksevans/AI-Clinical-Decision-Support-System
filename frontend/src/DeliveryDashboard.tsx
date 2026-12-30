import NeonatalMonitor from "./NeonatalMonitor"
import PostpartumMonitor from "./PostpartumMonitor"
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
  const [reviewing,setReviewing]=useState(false)
  const [busy,setBusy]=useState(false)
  const [version,setVersion]=useState(0)
  const [notice,setNotice]=useState("")
  function refresh(message="") {
    setNotice(message)
    setVersion(n=>n+1)
  }
  return <section className="wl-del">
    <header><div><small>MATERNITY · SIMULATION</small><h4>Delivery &amp; birth outcomes</h4></div>
      <button type="button" disabled={busy} aria-expanded={open} onClick={()=>{setOpen(!open);setReviewing(false);setNotice("")}}>
        {open?"Close delivery":"Open delivery"}</button></header>
    {open&&<button type="button" disabled={busy} onClick={()=>{setReviewing(!reviewing);setNotice("")}}>{reviewing?"Back to delivery":"Corrections and history"}</button>}
    {open&&reviewing&&<ReviewPanel {...props} setBusy={setBusy} busy={busy} close={()=>{setReviewing(false);refresh("Correction recorded. Open corrections and history to review.")}}/>}
    {open && !reviewing && <Panel key={JSON.stringify([props.patientId,props.episodeId,version])} {...props}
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
          <small>Recorded by {o.recorded_by}</small>
          {step===4&&b&&o.outcome_code==="live_birth"&&<NewbornCard row={o} baby={b} path={path} writable={writable&&b.status==="active"}/> }
          </article>
      })}
      {d?.status==="completed" && d.completed_at &&
        <PostpartumMonitor key={path} path={path} patient={patientId} episode={episodeId}
          delivery={d.id} writable={writable} lock={setBusy}/>}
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
              <label>Outcome code<input name="code" required maxLength={60}/><small>For a simulated live birth, enter live_birth to enable registration after completion.</small></label>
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

type ChildProfile = {
  id:string; first_name:string; last_name:string; medical_record_number:string
  sex:string; date_of_birth:string; is_active:boolean
  local_birth_time:string|null; utc_offset_minutes:number|null
}
function NewbornCard({row,baby,path,writable}:{row:Outcome;baby:Baby;path:string;writable:boolean}) {
  const url=path+"/outcomes/"+encodeURIComponent(row.id)+"/newborn"
  const [state,setState]=useState<{profile:ChildProfile|null;history:boolean}>()
  const [revision,reload]=useState(0)
  const [editing,edit]=useState(false)
  const [error,fail]=useState("")
  const [pending,review]=useState<{key:string;body:Record<string,string>} | null>(null)
  const [busy,lock]=useState(false)
  const saving=useRef(false)
  function refresh(){
    setState(undefined)
    fail("")
    edit(false)
    review(null)
    reload(n=>n+1)
  }
  useEffect(()=>{
    const controller=new AbortController()
    request(url,{signal:controller.signal}).then(x=>{
      if(controller.signal.aborted)return
      if(x.simulation_only!==true||x.maternal_patient_id!==row.patient_id||
        x.pregnancy_id!==row.pregnancy_id||x.delivery_id!==row.delivery_id||
        x.birth_outcome_id!==row.id||x.fetus_id!==baby.id||typeof x.history!=="boolean"||
        (x.profile!==null&&(!x.profile?.id||!x.history)))throw new Error("Newborn identity mismatch.")
      setState(x)
    }).catch(e=>{if(!controller.signal.aborted)fail(errorText(e))})
    return ()=>controller.abort()
  },[url,revision,row,baby.id])
  function prepare(event:FormEvent<HTMLFormElement>){
    event.preventDefault()
    if(pending||busy||!writable)return
    const form=new FormData(event.currentTarget)
    const body:Record<string,string>={}
    for(const name of ["first_name","last_name","sex","linked_by"]){
      body[name]=String(form.get(name)??"").trim()
      if(!body[name])return fail("Complete all newborn fields.")
    }
    fail("")
    review({key:crypto.randomUUID(),body})
  }
  async function save(){
    if(!pending||saving.current||!writable)return
    saving.current=true
    lock(true)
    fail("")
    try{
      const x=await request(url,{method:"POST",headers:{"Content-Type":"application/json","Idempotency-Key":pending.key},
        body:JSON.stringify({...pending.body,simulation_only:true,fetus_id:baby.id})})
      if(x.simulation_only!==true||x.maternal_patient_id!==row.patient_id||
         x.birth_outcome_id!==row.id||!x.newborn_patient_id)throw new Error("Check newborn identity before retrying.")
      refresh()
    }catch(e){fail(errorText(e))}
    finally{saving.current=false;lock(false)}
  }
  const child=state?.profile
  return <div className="wd-review">
    <strong>Newborn · {label(baby)}</strong>
    {!state&&!error&&<p role="status">Checking registration…</p>}
    {child?<><h4>{child.first_name} {child.last_name}</h4>
      <div className="wd-meta"><span>Medical record<b>{child.medical_record_number}</b></span>
      <span>Sex<b>{child.sex}</b></span><span>Date of birth<b>{child.date_of_birth}</b></span>
      <span>Birth time<b>{child.local_birth_time&&child.utc_offset_minutes===180?child.local_birth_time+" EAT":"Unavailable in EAT"}</b></span></div>
      <small>{child.is_active?"Active":"Inactive"} · Simulation only</small>
      <NeonatalMonitor key={url+"/"+child.id} url={url} childId={child.id}
        outcomeId={row.id} writable={writable&&child.is_active}/>
      </>:
      state?.history?<p>Previous link corrected. Review history before linking again.</p>:
      state&&(!writable?<p>Registration unavailable for this profile.</p>:!editing?
        <button type="button" onClick={()=>edit(true)}>Register newborn</button>:
        <form onSubmit={prepare}>
          <fieldset disabled={!!pending||busy}><legend>Simulated newborn</legend>
            <label>First name<input required name="first_name" maxLength={100}/></label>
            <label>Last name<input required name="last_name" maxLength={100}/></label>
            <label>Sex<select required name="sex" defaultValue=""><option value="">Select</option>
              <option>Female</option><option>Male</option><option>Unknown</option></select></label>
            <label>Linked by<input required name="linked_by" maxLength={120}/></label>
            <button type="button" onClick={refresh}>Cancel</button>
            <button className="wd-main" type="submit">Review newborn</button>
          </fieldset>
          {pending&&<div><p>Birth #{row.birth_order} · {label(baby)} · {stamp(row.birth_at)}</p>
            <p>{pending.body.first_name} {pending.body.last_name} · {pending.body.sex} · Linked by {pending.body.linked_by}</p>
            <button type="button" disabled={busy} onClick={()=>{review(null);fail("")}}>Edit newborn</button>
            <button type="button" className="wd-main" disabled={busy} onClick={save}>Confirm registration</button></div>}
        </form>)}
    {error&&<div role="alert">{error} <button type="button" onClick={refresh}>Reload profile</button></div>}
  </div>
}

type ReviewDelivery = {
  id:string; status:string
  targets:{id:string;fetus_id:string;birth_order:number;link_id:string|null}[]
  records:{record_type:string;record_id:string;fetus_id:string|null;corrected_at:string;corrected_by:string;reason:string}[]
}
type Choice = {scope:"delivery"|"outcome"|"link"; description:string; outcome_id?:string; link_id?:string}
function ReviewPanel({patientId,episodeId,babies,writable,setBusy,busy,close}:Props & {
  busy:boolean;setBusy:(v:boolean)=>void;close:()=>void
}){
  const base="/api/patients/"+encodeURIComponent(patientId)+"/pregnancies/"+encodeURIComponent(episodeId)+"/deliveries"
  const [items,show]=useState<ReviewDelivery[]>()
  const [selected,select]=useState<{id:string;choice:Choice}>()
  const [reason,explain]=useState("")
  const [error,fail]=useState("")
  const token=useRef("")
  const active=useRef(false)
  function subject(id:string){
    const baby=babies.find(b=>b.id===id&&b.pregnancy_id===episodeId)
    return baby?label(baby):"Fetus "+id
  }
  async function run(event:FormEvent<HTMLFormElement>){
    event.preventDefault()
    if(active.current)return
    const fields=new FormData(event.currentTarget)
    if(!items){
      token.current=String(fields.get("token")??"").trim()
      event.currentTarget.reset()
    }
    if(!token.current)return fail("Enter the simulation reviewer token.")
    active.current=true
    setBusy(true)
    fail("")
    try{
      const headers={Authorization:"Bearer "+token.current,"Content-Type":"application/json"}
      if(!items){
        const result=await request(base+"/review",{headers})
        if(result.patient_id!==patientId||result.pregnancy_id!==episodeId||result.simulation_only!==true||
          !Array.isArray(result.deliveries))throw new Error("Review scope mismatch.")
        show(result.deliveries)
        return
      }
      if(!writable||!selected||!reason.trim()||fields.get("confirmation")!=="on")return fail("Check the reason and confirmation.")
      const {scope,outcome_id,link_id}=selected.choice
      const result=await request(base+"/"+encodeURIComponent(selected.id)+"/corrections",{
        method:"POST",headers,body:JSON.stringify({scope,outcome_id,link_id,reason:reason.trim(),confirm_delivery_id:selected.id})})
      if(result.delivery_id!==selected.id||result.scope!==scope||result.simulation_only!==true)throw new Error("Check correction history.")
      token.current=""
      close()
    }catch(e){
      token.current=""
      show(undefined)
      select(undefined)
      explain("")
      const message=errorText(e)
      fail(message.includes("(503)")?"Simulation reviewer disabled on the server.":message.includes("(401)")?"Reviewer token rejected.":
        message+" Unlock again to verify current history before retrying.")
    }finally{active.current=false;setBusy(false)}
  }
  return <div className="wd-panel">
    <strong>Restricted review · Simulation only</strong>
    {!items?<form onSubmit={run} autoComplete="off"><fieldset disabled={busy}>
      <label className="wd-all">Reviewer token<input name="token" type="password" autoComplete="off" required/></label>
      <button type="submit" className="wd-main">Unlock history</button>
    </fieldset></form>:<>
      <button type="button" disabled={busy} onClick={()=>{token.current="";show(undefined);select(undefined);explain("");fail("")}}>Lock review</button>
      {!items.length&&<p>No deliveries recorded for this pregnancy.</p>}
      {items.map(d=>{
        const choices:Choice[]=[]
        for(const t of d.targets){
          const name="Birth #"+t.birth_order+" · "+subject(t.fetus_id)
          if(t.link_id)choices.push({scope:"link",description:"Newborn link only · "+name,outcome_id:t.id,link_id:t.link_id})
          if(d.status==="in_progress")choices.push({scope:"outcome",description:"Outcome and any linked record · "+name,outcome_id:t.id})
        }
        choices.push({scope:"delivery",description:"Entire delivery and all current outcomes and links"})
        return <article key={d.id}>
          <strong>{d.status.replaceAll("_"," ")} · {d.id}</strong>
          {d.targets.map(t=><p key={t.id}>Birth #{t.birth_order} · {subject(t.fetus_id)} · {t.link_id?"Linked":"No current link"}</p>)}
          <h4>Correction history ({d.records.length})</h4>
          {d.records.map(r=><div className="wd-review" key={r.record_type+r.record_id}>
            <strong>{r.record_type} {r.fetus_id&&subject(r.fetus_id)}</strong>
            <div>{stamp(r.corrected_at)} · {r.corrected_by}</div><p>{r.reason}</p><small>{r.record_id}</small>
          </div>)}
          {d.status==="entered_in_error" &&
            <PostpartumMonitor key={d.id} path={base+"/"+encodeURIComponent(d.id)}
              patient={patientId} episode={episodeId} delivery={d.id} writable={false} archive/>}
          {writable&&["draft","in_progress","completed"].includes(d.status)&&!selected&&
            choices.map(c=><button type="button" key={c.scope+c.outcome_id} onClick={()=>{select({id:d.id,choice:c});fail("")}}>{c.description}</button>)}
          {selected?.id===d.id&&<form onSubmit={run}>
            <fieldset disabled={busy}>
              <legend>Mark as entered in error</legend>
              <div className="wd-all">{selected.choice.description}
                <p>History remains. Newborn patients remain registered. This screen cannot undo the correction or relink a corrected newborn.</p>
                {selected.choice.scope==="delivery"&&<p>This includes both twins when present and any records added before confirmation.</p>}
              </div>
              <label className="wd-all">Correction reason<textarea required maxLength={4000} value={reason} onChange={e=>explain(e.target.value)}/></label>
              <label className="wd-all"><input type="checkbox" name="confirmation" required/>I confirm this scope and its consequences.</label>
              <button type="button" onClick={()=>{select(undefined);explain("");fail("")}}>Cancel</button>
              <button type="submit" disabled={!reason.trim()}>Confirm correction</button>
            </fieldset>
          </form>}
        </article>
      })}
    </>}
    {error&&<p role="alert">{error}</p>}
  </div>
}
