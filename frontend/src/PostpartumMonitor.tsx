import FamilyFollowups from "./FamilyFollowups"
import CarePanel from "./NeonatalCare"
import {useEffect,useRef,useState} from "react"
import "./PostpartumMonitor.css"

type Props={path:string;patient:string;episode:string;delivery:string;writable:boolean;archive?:boolean;lock?:(v:boolean)=>void}
const fields=[
  ["maternal_pulse","Maternal pulse"],["uterine_tone","Uterine tone"],
  ["vaginal_bleeding","Vaginal bleeding"],["lochia","Lochia"]
] as const
type Reading={code:string;number_value:number|string|null;text_value:string|null;missing_reason:string|null}
type Row={panel_id:string;observed_at:string;recorded_by:string;notes:string|null;readings:Reading[]}
type Data={completed_at:string;historical_only:boolean;items:Row[]}
const date=new Intl.DateTimeFormat("en-GB",{timeZone:"Africa/Nairobi",dateStyle:"medium",timeStyle:"short"})
const stamp=(s:string)=>date.format(new Date(s))
const localNow=()=>new Date(Date.now()+10800000).toISOString().slice(0,19)
const read=(row:Row,key:string)=>row.readings.find(r=>r.code===key)
function display(r?:Reading){
  if(!r)return "—"
  if(r.missing_reason)return "Missing: "+r.missing_reason
  return r.number_value!=null?String(r.number_value)+" bpm":r.text_value??"—"
}
function Pulse({rows}:{rows:Row[]}){
  const samples=rows.slice().reverse().filter(r=>read(r,"maternal_pulse"))
    .map(r=>({t:Date.parse(r.observed_at),v:read(r,"maternal_pulse")?.number_value}))
  const points=samples.flatMap(s=>s.v==null?[]:[Number(s.v)])
  if(points.length<2)return <p>Two pulse readings are needed to show a trend.</p>
  const lo=Math.min(...points),hi=Math.max(...points),start=samples[0]!.t,end=samples[samples.length-1]!.t
  let move=true, line=""
  const dots=samples.map(({t,v},i)=>{
    if(v==null){move=true;return null}
    const x=20+480*(end===start?i/(samples.length-1):(t-start)/(end-start))
    const y=hi===lo?56:92-72*(Number(v)-lo)/(hi-lo)
    line+=(move?"M":"L")+x+" "+y+" "
    move=false
    return <circle key={i} cx={x} cy={y} r="4" fill="#08786f"><title>{stamp(new Date(t).toISOString())} · {v} bpm</title></circle>
  })
  return <div><strong>Pulse · {lo}–{hi} bpm</strong>
    <svg viewBox="0 0 520 112" role="img" aria-label={"Pulse, chronological order: "+samples.map(s=>s.v??"missing").join(", ")}>
      {[20,56,92].map(y=><path key={y} d={"M20 "+y+" H500"} stroke="#d8e4e9"/>)}
      <path d={line} fill="none" stroke="#08786f" strokeWidth="2.5"/>{dots}
    </svg>
    <div className="ppbar"><small>{stamp(new Date(start).toISOString())}</small><small>{stamp(new Date(end).toISOString())}</small></div>
  </div>
}
export default function PostpartumMonitor({path,patient,episode,delivery,writable,archive,lock}:Props){
  const url=path+"/postpartum/observations"
  const [open,toggle]=useState(!archive)
  const [data,set]=useState<Data>()
  const [revision,refresh]=useState(0)
  const [problem,fail]=useState("")
  const [notice,tell]=useState("")
  const [busy,saving]=useState(false)
  const [pending,review]=useState<{key:string;body:string;summary:string}>()
  const sending=useRef(false)
  const [from,start]=useState(""),[to,end]=useState("")
  const [page,go]=useState(0)
  const form=useRef<HTMLFormElement>(null)
  useEffect(()=>{
    if(!open)return
    const abort=new AbortController()
    set(undefined);fail("");go(0)
    async function load(){
      const items:Row[]=[], ids=new Set<string>()
      for(let n=1;;n++){
        const res=await fetch(url+"?limit=100&page="+n,{signal:abort.signal,cache:"no-store",redirect:"error"})
        if(!res.ok)throw new Error(res.status===409?"No completed delivery history available.":"History unavailable ("+res.status+").")
        const d=await res.json()
        if(d.patient_id!==patient||d.pregnancy_id!==episode||d.delivery_id!==delivery||
          d.simulation_only!==true||!Array.isArray(d.items)||!Number.isSafeInteger(d.total)||
          !Number.isFinite(Date.parse(d.completed_at))||
          !["completed","entered_in_error"].includes(d.delivery_status)||
          d.historical_only!==(d.delivery_status==="entered_in_error")||(archive&&!d.historical_only))
          throw new Error("Delivery identity or status mismatch.")
        for(const row of d.items){
          if(!row.panel_id||ids.has(row.panel_id)||!Array.isArray(row.readings)||
            !(Date.parse(row.observed_at)>=Date.parse(d.completed_at)))throw new Error("History changed. Refresh to reload.")
          ids.add(row.panel_id);items.push(row)
        }
        if(items.length===d.total){
          if(!abort.signal.aborted)set({...d,items})
          return
        }
        if(!d.items.length||items.length>d.total)throw new Error("Incomplete history. Please refresh.")
      }
    }
    load().catch(e=>{if(!abort.signal.aborted)fail(e.message)})
    return ()=>abort.abort()
  },[url,patient,episode,delivery,revision,open,archive])
  const rows=(data?.items??[]).filter(r=>{
    const t=Date.parse(r.observed_at)
    return (!from||t>=Date.parse(from+"T00:00:00+03:00"))&&(!to||t<Date.parse(to+"T00:00:00+03:00")+86400000)
  })
  const allowed=writable&&data&&!data.historical_only&&!archive
  async function save(){
    if(!pending||!allowed||sending.current)return
    sending.current=true;saving(true);lock?.(true);tell("")
    try{
      const res=await fetch(url,{method:"POST",redirect:"error",headers:{"Content-Type":"application/json","Idempotency-Key":pending.key},body:pending.body})
      const reply=await res.json()
      if(!res.ok)throw new Error(reply.detail?.message??("Submission rejected ("+res.status+"). Review the details."))
      if(reply.panel_id!==pending.key||reply.patient_id!==patient||reply.pregnancy_id!==episode||reply.simulation_only!==true)
        throw new Error("Receipt mismatch. Refresh history before retrying.")
      tell(reply.created?"Observation saved.":"Already saved. No duplicate created.")
      review(undefined);form.current?.reset();start("");end("");refresh(v=>v+1)
    }catch(e){tell(e instanceof TypeError?"Save unconfirmed. Retry the same submission.":String(e))}
    finally{sending.current=false;saving(false);lock?.(false)}
  }
  return <div className="ppwall">
    <div className="ppbar"><strong>Postpartum monitoring</strong><small>Simulation · EAT</small>
      <button type="button" disabled={busy||!!pending} onClick={()=>archive?toggle(!open):refresh(v=>v+1)}>{archive?(open?"Hide history":"View history"):"Refresh"}</button>
    </div>
    {open&&<>
      {notice&&<p role="status">{notice}</p>}
      {problem?<p role="alert">{problem}</p>:!data?<p>Loading observations…</p>:<>
        <p>Delivery completed {stamp(data.completed_at)} · {data.historical_only?"Entered in error · Historical only":allowed?"Maternal observations":"Read only"}</p>
        <div className="ppgrid">{fields.map(([key,label])=>{
          const row=data.items.find(item=>read(item,key))
          return <div className="ppcard" key={key}><small>{label}</small>
            <b>{row?display(read(row,key)):"No reading"}</b><small>{row?stamp(row.observed_at):"Awaiting observation"}</small></div>
        })}</div>
        {allowed&&<details><summary>Record postpartum observation</summary>
          <form ref={form} onSubmit={e=>{
            e.preventDefault()
            if(pending||busy)return
            const fd=new FormData(e.currentTarget)
            const val=(k:string)=>String(fd.get(k)??"").trim()
            const observed_at=val("time")+"+03:00"
            if(!(Date.parse(observed_at)>=Date.parse(data.completed_at)&&Date.parse(observed_at)<=Date.now()))
              return tell("Choose an EAT time from delivery completion through now.")
            const entries=fields.filter(([k])=>val(k))
            if(!entries.length||!val("by"))return tell("Enter the recorder and at least one measurement.")
            const readings=entries.map(([code])=>code==="maternal_pulse"?
              {code,revision:1,unit:"/min",number_value:Number(val(code))}:{code,revision:1,unit:"-",text_value:val(code)})
            tell("")
            review({key:crypto.randomUUID(),summary:[val("by"),stamp(observed_at),...entries.map(([k,l])=>l+": "+val(k)),val("notes")].filter(Boolean).join(" · "),
              body:JSON.stringify({subject_type:"maternal",simulation_only:true,setting:"Postpartum simulation",recorded_by:val("by"),observed_at,notes:val("notes")||null,readings})})
          }}>
            <fieldset disabled={busy||!!pending} className="ppgrid">
              <label>Recorded by<input name="by" required maxLength={120}/></label>
              <label>Observed at (EAT)<input type="datetime-local" name="time" step="1" defaultValue={localNow()} required/></label>
              {fields.map(([k,l])=><label key={k}>{l}{k==="maternal_pulse"?<input name={k} type="number" min="0" step="any" placeholder="bpm"/>:<input name={k} maxLength={200}/>}</label>)}
              <label>Notes<textarea name="notes" maxLength={3000}/></label>
              <button type="submit">Review observation</button>
            </fieldset>
          </form>
          {pending&&<div><p>{pending.summary}</p><div className="ppbar">
            <button type="button" disabled={busy} onClick={()=>review(undefined)}>Edit</button>
            <button type="button" disabled={busy} onClick={save}>{busy?"Saving…":"Confirm and save"}</button></div></div>}
        </details>}
        <CarePanel key={path} url={path+"/postpartum/care"} maternal={{patient,episode,delivery}}
          writable={!!allowed&&!busy&&!pending}/>
        {!archive&&!data.historical_only&&<FamilyFollowups key={delivery} path={path} patient={patient}
          episode={episode} delivery={delivery} writable={!!allowed}/>}
        <h4>Observation history · {rows.length}</h4>
        <div className="ppbar">
          <label>From<input type="date" value={from} onChange={e=>{start(e.target.value);go(0)}}/></label>
          <label>Through<input type="date" value={to} onChange={e=>{end(e.target.value);go(0)}}/></label>
          <button type="button" onClick={()=>{start("");end("");go(0)}}>Clear dates</button>
        </div>
        {from&&to&&from>to?<p role="alert">Start date must be on or before end date.</p>:!rows.length?<p>No observations in this period.</p>:<>
          <Pulse rows={rows}/>
          {rows.slice(page*5,page*5+5).map(r=><div className="ppentry" key={r.panel_id}>
            <strong>{stamp(r.observed_at)}</strong> · {r.recorded_by}
            <div>{fields.filter(([k])=>read(r,k)).map(([k,l])=>l+": "+display(read(r,k))).join(" · ")}</div>
            {r.notes&&<small>{r.notes}</small>}
          </div>)}
          {rows.length>5&&<div className="ppbar"><button type="button" disabled={!page} onClick={()=>go(page-1)}>Previous</button>
            {page+1} / {Math.ceil(rows.length/5)}<button type="button" disabled={(page+1)*5>=rows.length} onClick={()=>go(page+1)}>Next</button></div>}
        </>}
      </>}
    </>}
  </div>
}
