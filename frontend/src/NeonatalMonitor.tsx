import NeonatalCare from "./NeonatalCare"
import {useEffect,useRef,useState} from "react"
import "./NeonatalMonitor.css"

type Field={code:string;kind:string;unit:string;label:string}
type Item={apgar_total?:number;id:string;observed_at:string;recorded_by:string;readings:Record<string,{value:string|number;unit:string}>}
type History={items:Item[];more:boolean;fields:Field[]}
type Props={url:string;childId:string;outcomeId:string;writable:boolean}
const eat=new Intl.DateTimeFormat("en-GB",{timeZone:"Africa/Nairobi",dateStyle:"medium",timeStyle:"medium"})
const components=[
  ["apgar_appearance","Appearance"],["apgar_pulse","Pulse"],["apgar_grimace","Grimace"],
  ["apgar_activity","Activity"],["apgar_respiration","Respiration"]
] as const
function Timeline({data,childId,outcomeId}:{data:History;childId:string;outcomeId:string}){
  const [blocked,warn]=useState(false)
  function preview(){
    const win=window.open("","_blank")
    warn(!win)
    if(!win)return
    win.opener=null
    const doc=win.document
    doc.title="WardLight neonatal report"
    const style=doc.createElement("style")
    style.textContent=`
      @page{size:A4;margin:16mm}
      body{font:15px/1.5 system-ui;color:#173349;max-width:780px;margin:auto;padding:16px;overflow-wrap:anywhere}
      h1{font-size:25px;margin:8px 0}h2{font-size:16px;margin:4px 0;color:#086558}
      article{break-inside:avoid;border-top:1px solid #93b7b5;padding:10px 0}
      button{padding:10px;background:#075d56;color:white;border:0;border-radius:6px;margin:0 10px 12px 0}
      header{border-left:5px solid #08796d;padding-left:12px;margin-bottom:18px}
      @media print{button{display:none}body{font-size:10pt;padding:0}header{break-inside:avoid}}
    `
    doc.head.append(style)
    function add<K extends keyof HTMLElementTagNameMap>(tag:K,text:string,parent:HTMLElement=doc.body){
      const el=doc.createElement(tag)
      el.textContent=text
      parent.append(el)
      return el
    }
    add("button","Print or save PDF").onclick=()=>win.print()
    add("button","Close").onclick=()=>win.close()
    const head=add("header","WARDLIGHT AI · SIMULATION ONLY")
    add("h1","Newborn observation report",head)
    add("div","Newborn ID · "+childId,head)
    add("div","Birth outcome · "+outcomeId,head)
    add("div","Generated "+eat.format(new Date())+" EAT",head)
    add("div",(from||"Earliest")+" to "+(to||"Latest")+" · "+rows.length+" records · All times EAT",head)
    add("h2","Growth and feeding · Selected period")
    for(const s of summary)add("p",[s.label,s.value,s.note].filter(Boolean).join(" · "))
    add("h2","Observation history")
    for(const r of rows){
      const section=add("article","")
      add("h2",eat.format(new Date(r.observed_at))+" · "+r.recorded_by,section)
      if(r.apgar_total!=null)add("strong","Apgar total "+r.apgar_total+"/10",section)
      for(const [key,v] of Object.entries(r.readings)){
        const label=data.fields.find(f=>f.code===key)?.label??components.find(c=>c[0]===key)?.[1]??key.replaceAll("_"," ")
        add("div",label+" · "+v.value+(v.unit&&v.unit!=="-"?" "+v.unit:""),section)
      }
    }
    add("footer","Simulation only · No clinical interpretation")
  }
  const [code,choose]=useState("heart_rate")
  const [from,start]=useState(""),[to,end]=useState("")
  const [page,go]=useState(0)
  const rows=data.items.filter(r=>{
    const t=Date.parse(r.observed_at)
    return (!from||t>=Date.parse(from+"T00:00:00+03:00"))&&(!to||t<Date.parse(to+"T00:00:00+03:00")+86400000)
  })
  const growth=["neonatal_weight","recumbent_length","head_circumference"]
  const totals=["oral_intake","enteral_intake","urine_output","stool_output","breastfeeding_duration"]
  const fmt=new Intl.NumberFormat("en-GB",{maximumFractionDigits:3})
  const signed=(v:number)=>(v>0?"+":"")+fmt.format(v)
  const summary=[...growth,...totals].map(key=>{
    const field=data.fields.find(f=>f.code===key)
    const label=field?.label??key.replaceAll("_"," ")
    const points=rows.flatMap(r=>{
      const reading=r.readings[key]
      return reading&&typeof reading.value==="number"&&reading.unit===field?.unit?
        [{v:reading.value,t:Date.parse(r.observed_at)}]:[]
    }).reverse()
    const first=points[0],last=points[points.length-1]
    const unit=field?.unit??""
    if(!first||!last)return {key,label,value:"No entries",note:""}
    if(totals.includes(key))return {key,label,value:fmt.format(points.reduce((s,x)=>s+x.v,0))+" "+unit,
      note:points.length+" recorded · Period total"}
    const delta=last.v-first.v
    const pct=first.v>0&&Number.isFinite(delta/first.v*100)?" ("+signed(delta/first.v*100)+"%)":""
    const baseline=points.length===1?"Only entry":first.t===last.t?"Same timestamp":
      signed(delta)+" "+unit+pct+" from "+first.v+" "+unit+" on "+eat.format(new Date(first.t))
    return {key,label,value:last.v+" "+unit,note:eat.format(new Date(last.t))+" · "+baseline}
  })
  const values=rows.slice().reverse().flatMap(r=>{
    const v=r.readings[code]?.value
    return typeof v==="number"?[{t:Date.parse(r.observed_at),v}]:[]
  })
  const a=values[0],b=values[values.length-1]
  const lo=values.reduce((n,p)=>Math.min(n,p.v),Infinity),hi=values.reduce((n,p)=>Math.max(n,p.v),-Infinity)
  const coords=values.map(p=>[a&&b&&b.t>a.t?20+440*(p.t-a.t)/(b.t-a.t):240,hi===lo?66:116-100*(p.v-lo)/(hi-lo)] as const)
  const unit=data.fields.find(f=>f.code===code)?.unit
  return <div className="neotrend">
    <h4>Observation timeline · EAT</h4>
    <div className="neogrid">
      <label>From<input type="date" value={from} onChange={e=>{start(e.target.value);go(0)}}/></label>
      <label>Through<input type="date" value={to} onChange={e=>{end(e.target.value);go(0)}}/></label>
    </div>
    <button type="button" onClick={()=>{start("");end("");go(0)}}>Clear dates</button>
    <button type="button" disabled={!rows.length} onClick={preview}>Preview newborn report</button>
    {blocked&&<p role="alert">Allow pop-ups to preview this report.</p>}
    {from&&to&&from>to?<p role="alert">Check the date order.</p>:<>
      <section className="growth16">
        <h4>Growth · Latest and change since first entry</h4>
        <small>Selected dates · EAT · Select a card to plot its trend</small>
        {[growth,totals].map((keys,i)=><div key={i}>
          {i===1&&<><h4>Feeding and output</h4><small>Enter each amount once per event. Totals cover recorded events only.</small></>}
          <div className="cards16">{summary.filter(s=>keys.includes(s.key)).map(s=>
            <button type="button" key={s.key} data-metric={s.key} aria-pressed={code===s.key}
              onClick={()=>choose(s.key)}>
              <span>{s.label}</span><strong>{s.value}</strong><small>{s.note}</small>
            </button>)}</div>
        </div>)}
      </section>
      <label>Trend<select value={code} onChange={e=>choose(e.target.value)}>
        {data.fields.filter(f=>f.kind==="number").map(f=><option key={f.code} value={f.code}>{f.label} ({f.unit})</option>)}
      </select></label>
      {a&&b?<div className="neoplot">
        <b>Latest {b.v} {unit}</b> · {eat.format(new Date(b.t))}
        <p>{values.length} readings · Range {lo}–{hi} {unit}</p>
        {values.length>1&&<>
          <svg role="img" aria-label={"Chronological values: "+values.map(v=>v.v).join(", ")} viewBox="0 0 480 134">
            {[16,66,116].map(y=><path key={y} d={"M20 "+y+" H460"} stroke="#dce7ec"/>)}
            <polyline points={coords.map(p=>p.join(",")).join(" ")} fill="none" stroke="#087970" strokeWidth="3"/>
            {coords.map(([x,y],i)=><circle key={i} cx={x} cy={y} r="5" fill="#07675f"><title>{eat.format(new Date(values[i]!.t))} · {values[i]!.v} {unit}</title></circle>)}
          </svg>
          <small>{eat.format(new Date(a.t))} to {eat.format(new Date(b.t))}</small>
        </>}
      </div>:<p>No readings for this measurement in the period.</p>}
      <p>{rows.length} records · Newest first</p>
      {rows.slice(page*10,page*10+10).map(r=><div key={r.id} className="neorow">
        <strong>{eat.format(new Date(r.observed_at))}</strong> · {r.recorded_by}
        {r.apgar_total!=null?<div className="neoap">
          <b>Apgar · {r.readings.minutes_after_birth?.value} min · {r.apgar_total}/10</b>
          <div className="neogrid">{components.map(([k,l])=><div key={k}><small>{l}</small><b>{r.readings[k]?.value}</b></div>)}</div>
        </div>:<div className="neogrid">{data.fields.map(f=>{
          const v=r.readings[f.code]
          return v?<div key={f.code}><small>{f.label}</small><b>{v.value} {v.unit==="-"?"":v.unit}</b></div>:null
        })}</div>}
      </div>)}
      {rows.length>10&&<><button type="button" disabled={!page} onClick={()=>go(page-1)}>Previous</button>
        Page {page+1} of {Math.ceil(rows.length/10)}
        <button type="button" disabled={(page+1)*10>=rows.length} onClick={()=>go(page+1)}>Next</button></>}
    </>}
  </div>
}

export default function NeonatalMonitor({url,childId,outcomeId,writable}:Props){
  const endpoint=url+"/"+encodeURIComponent(childId)+"/observations"
  const [open,toggle]=useState(false)

  const [version,reload]=useState(0)
  const [data,set]=useState<History>()
  const [error,fail]=useState("")
  const [message,tell]=useState("")
  const [busy,lock]=useState(false)
  const [pending,review]=useState<{body:string;key:string;summary:string}>()
  const saving=useRef(false)
  useEffect(()=>{
    if(!open)return
    const abort=new AbortController()
    set(undefined);fail("")
    async function load(){
      const items:Item[]=[]
      const ids=new Set<string>()
      for(let page=1;page<=1000000;page++){
      const res=await fetch(endpoint+"?page="+page,{signal:abort.signal,cache:"no-store",redirect:"error"})
      if(!res.ok)throw new Error("Newborn history unavailable. Refresh the delivery.")
      const result=await res.json()
      if(result.child_id!==childId||result.outcome_id!==outcomeId||result.simulation_only!==true||
        !Array.isArray(result.items)||!Array.isArray(result.fields))throw new Error("Newborn identity mismatch.")
      for(const item of result.items){
        if(!item.id||ids.has(item.id))throw new Error("Records changed. Reload history.")
        ids.add(item.id);items.push(item)
      }
      if(!result.more){
        if(!abort.signal.aborted)set({...result,items})
        return
      }
      if(!result.items.length)break
      }
      throw new Error("Incomplete history. Reload.")
    }
    load().catch(e=>{if(!abort.signal.aborted)fail(e.message)})
    return ()=>abort.abort()
  },[endpoint,childId,outcomeId,version,open])
  async function save(){
    if(!pending||!writable||saving.current)return
    saving.current=true;lock(true)
    try{
      const res=await fetch(endpoint,{method:"POST",redirect:"error",headers:{"Content-Type":"application/json","Idempotency-Key":pending.key},body:pending.body})
      if(!res.ok){tell("Rejected ("+res.status+"). Check the time, values, prior assessments and newborn link.");return}
      const result=await res.json()
      if(result.id!==pending.key||result.child_id!==childId||result.outcome_id!==outcomeId||result.simulation_only!==true)throw new Error()
      review(undefined);tell("Observation saved.");reload(v=>v+1)
    }catch{tell("Save unconfirmed. Retry without editing to reuse the same request.")}
    finally{saving.current=false;lock(false)}
  }
  return <div className="wlneo">
    <button type="button" aria-expanded={open} disabled={busy||!!pending} onClick={()=>toggle(!open)}>{open?"Close newborn monitoring":"Newborn monitoring"}</button>
    {open&&<>
      <h4>Newborn observations · EAT</h4><small>Simulation only · Entered values only · No clinical interpretation</small>
      <NeonatalCare key={endpoint} url={url+"/"+encodeURIComponent(childId)+"/care"} childId={childId} outcomeId={outcomeId} writable={writable}/>
      {message&&<p role="status">{message}</p>}
      {error?<p role="alert">{error}</p>:!data?<p>Loading…</p>:<>
        {writable&&<details><summary>Record Apgar assessment</summary>
          <form onSubmit={e=>{
            e.preventDefault()
            if(busy||pending)return
            const fd=new FormData(e.currentTarget)
            const by=String(fd.get("by")??"").trim()
            const minute=Number(fd.get("minute"))
            if(!by||components.some(([k])=>!["0","1","2"].includes(String(fd.get(k)))))return tell("Complete every field.")
            const scores=Object.fromEntries(components.map(([k])=>[k,Number(fd.get(k))]))
            tell("")
            review({key:crypto.randomUUID(),body:JSON.stringify({recorded_by:by,simulation_only:true,minutes_after_birth:minute,components:scores}),
              summary:[by,minute+" min after birth",...components.map(([k,l])=>l+" "+scores[k]),"Total "+Object.values(scores).reduce((v,n)=>v+n,0)+"/10"].join(" · ")})
          }}>
            <fieldset disabled={busy||!!pending}>
              <label>Assessed by<input name="by" required maxLength={120}/></label>
              <label>Minutes after birth<select name="minute" required defaultValue="">
                <option value="">Select time</option>{[1,5,10,15,20].map(v=><option key={v} value={v}>{v} min</option>)}
              </select></label>
              {components.map(([k,l])=><label key={k}>{l}<select required name={k} defaultValue="">
                <option value="">Select value</option>{[0,1,2].map(n=><option key={n} value={n}>{n}</option>)}
              </select></label>)}
              <button type="submit">Review Apgar</button>
            </fieldset>
          </form>
        </details>}
        {writable&&<details><summary>Record observation</summary>
          <p>Use individual amounts for feeds and output. Leave unmeasured fields blank.</p>
          <form onSubmit={e=>{
            e.preventDefault()
            if(pending||busy)return
            const values=new FormData(e.currentTarget)
            const get=(k:string)=>String(values.get(k)??"").trim()
            const entries=data.fields.filter(f=>get(f.code))
            if(!entries.length||!get("by"))return tell("Enter a recorder and at least one reading.")
            const observed_at=get("at")+"+03:00"
            const readings=Object.fromEntries(entries.map(f=>[f.code,f.kind==="number"?Number(get(f.code)):get(f.code)]))
            tell("")
            review({key:crypto.randomUUID(),body:JSON.stringify({simulation_only:true,recorded_by:get("by"),observed_at,readings}),
              summary:[get("by"),eat.format(new Date(observed_at)),...entries.map(f=>f.label+": "+get(f.code)+" "+(f.unit==="-"?"":f.unit))].join(" · ")})
          }}>
            <fieldset disabled={busy||!!pending}>
              <label>Recorded by<input required name="by" maxLength={120}/></label>
              <label>Observation time (EAT)<input required name="at" type="datetime-local" step="1" defaultValue={new Date(Date.now()+10800000).toISOString().slice(0,19)}/></label>
              {data.fields.map(f=><label key={f.code}>{f.label} {f.unit==="-"?"":"("+f.unit+")"}
                {f.kind==="number"?<input type="number" name={f.code} step="any" min={f.code==="body_temperature"?undefined:0} max={f.unit==="%"?100:undefined}/>:<input name={f.code} maxLength={250}/>}
              </label>)}
              <button type="submit">Review readings</button>
            </fieldset>
          </form>
        </details>}
          {writable&&pending&&<div><p>{pending.summary}</p><button type="button" disabled={busy} onClick={()=>review(undefined)}>Edit</button>
          <button type="button" disabled={busy} onClick={save}>{busy?"Saving…":"Confirm newborn readings"}</button></div>}
        {!writable&&<p>Read only</p>}
        <Timeline data={data} childId={childId} outcomeId={outcomeId}/>
      </>}
      <button type="button" disabled={busy||!!pending} onClick={()=>reload(v=>v+1)}>Reload history</button>
    </>}
  </div>
}
