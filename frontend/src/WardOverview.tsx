import {useEffect,useState} from "react"
import "./WardOverview.css"

type Row={reference:string;delivery:string|null;person:string;stage:string;care:string;visit:string;due:string|null;started:string|null;completed:string|null}
type Snapshot={rows:Row[];as_of:string}
const stamp=(s:string)=>new Date(s).toLocaleString("en-GB",{timeZone:"Africa/Nairobi",dateStyle:"medium",timeStyle:"short"})
const stages:Record<string,string>={pregnancy:"Pregnancy",draft:"Draft",in_progress:"In labour",completed:"Delivered"}
const mother=(r:Row)=>r.person==="Mother"
const groups:[string,(r:Row)=>boolean][]=[
  ["All records",()=>true],["Mothers",mother],["Newborns",r=>!mother(r)],
  ["Active labour",r=>mother(r)&&r.stage==="in_progress"],
  ["Deliveries",r=>mother(r)&&r.stage==="completed"],
  ["Mothers in care",r=>mother(r)&&r.care==="In care"],
  ["Babies in care",r=>!mother(r)&&r.care==="In care"],
  ["Discharged",r=>r.care==="Discharged"],["Upcoming",r=>r.visit==="Upcoming"],
  ["Overdue",r=>r.visit==="Overdue"]
]
const columns=["Episode / delivery","Person","Delivery stage","Care","Follow-up","Appointment · EAT"]
function cells(r:Row){
  return [r.reference+(r.delivery?" / "+r.delivery:""),r.person,stages[r.stage]??r.stage,r.care,r.visit,r.due?stamp(r.due):"—"]
}
export default function WardOverview(){
  const [open,toggle]=useState(false)
  const [data,set]=useState<Snapshot>()
  const [error,fail]=useState("")
  const [version,reload]=useState(0)
  const [group,pick]=useState(0)
  const [query,search]=useState("")
  const [visit,select]=useState("")
  const [page,go]=useState(0)
  const [sort,order]=useState("family")
  useEffect(()=>{
    if(!open)return
    const ac=new AbortController()
    set(undefined);fail("");go(0)
    fetch("/api/maternity/operations",{cache:"no-store",signal:ac.signal,redirect:"error"}).then(async res=>{
      if(!res.ok)throw Error()
      const snap=await res.json()
      if(snap.simulation_only!==true||!Array.isArray(snap.rows)||!Number.isFinite(Date.parse(snap.as_of)))throw Error()
      if(!ac.signal.aborted)set(snap)
    }).catch(()=>{if(!ac.signal.aborted)fail("Ward overview unavailable. Refresh to retry.")})
    return ()=>ac.abort()
  },[open,version])
  const all=data?.rows??[]
  const narrowed=all.filter(r=>(!visit||r.visit===visit)&&cells(r).join(" ").toLowerCase().includes(query.trim().toLowerCase()))
  const current=groups[group]!
  const rows=narrowed.filter(current[1])
  if(sort==="due")rows.sort((a,b)=>(a.due?Date.parse(a.due):Infinity)-(b.due?Date.parse(b.due):Infinity))
  if(sort==="recent")rows.sort((a,b)=>Date.parse(b.completed||b.started||"1970-01-01")-Date.parse(a.completed||a.started||"1970-01-01"))
  function print(){
    const w=window.open("","_blank")
    if(!w){fail("Allow pop-ups to preview the report.");return}
    w.opener=null
    const doc=w.document
    doc.title="WardLight operations report"
    function add<K extends keyof HTMLElementTagNameMap>(tag:K,text:string,parent:HTMLElement=doc.body){
      const n=doc.createElement(tag);n.textContent=text;parent.append(n);return n
    }
    add("style","@page{size:A4 landscape;margin:13mm}body{font:13px system-ui;color:#17334b}table{width:100%;border-collapse:collapse}td,th{text-align:left;padding:8px;border-bottom:1px solid #aac}tr{break-inside:avoid}@media print{button{display:none}}")
    add("button","Print or save PDF").onclick=()=>w.print()
    add("h1","Maternity and newborn operations · SIMULATION ONLY")
    add("p",stamp(data!.as_of)+" EAT · "+current[0]+" · "+(visit||"All visit states")+" · "+rows.length+" matching records")
    const table=add("table",""),head=add("tr","",add("thead","",table)),body=add("tbody","",table)
    columns.forEach(c=>add("th",c,head))
    rows.forEach(r=>{const tr=add("tr","",body);cells(r).forEach(v=>add("td",v,tr))})
  }
  return <section className="wo20">
    <div className="wohead"><div><small>SIMULATION · ALL FAMILIES</small><h3>Ward overview</h3></div>
      <button type="button" aria-expanded={open} onClick={()=>toggle(!open)}>{open?"Hide overview":"Open overview"}</button></div>
    {open&&<>
      <div className="wohead"><small>{data?"Snapshot · "+stamp(data.as_of)+" EAT":"Maternity and newborn care"}</small>
      <button type="button" onClick={()=>reload(v=>v+1)}>Refresh overview</button></div>
      {error&&<p role="alert">{error}</p>}
      {!data&&!error&&<p role="status">Loading ward records…</p>}
      {data&&<>
        <div className="wotools">
          <label>Search records<input type="search" placeholder="Episode, delivery or status" value={query} onChange={e=>{search(e.target.value);go(0)}}/></label>
          <label>Visit status<select value={visit} onChange={e=>{select(e.target.value);go(0)}}><option value="">All visits</option>
            {["Upcoming","Overdue","Completed","Missed","Cancelled","Unscheduled"].map(v=><option key={v}>{v}</option>)}</select></label>
          <label>Order<select value={sort} onChange={e=>{order(e.target.value);go(0)}}><option value="family">By family</option><option value="due">Appointment first</option><option value="recent">Recent deliveries</option></select></label>
        </div>
        <div className="wocards">{groups.map(([label,test],i)=><button key={label} type="button" aria-pressed={group===i} onClick={()=>{pick(i);go(0)}}>
          <strong>{narrowed.filter(test).length}</strong>{label}</button>)}</div>
        <small>Counts reflect search and visit filters. One mother per episode or delivery, one newborn per current live birth. Categories overlap.</small>
        <div className="wohead"><b aria-live="polite">{current[0]} · {rows.length}</b>
          <button type="button" onClick={()=>{pick(0);search("");select("");go(0);order("family")}}>Reset filters</button>
          <button type="button" disabled={!rows.length} onClick={print}>Preview ward report</button></div>
        {!rows.length?<p>No matching records.</p>:<div className="wolist">
          {rows.slice(page*12,page*12+12).map((r,i)=><div className="worecord" key={i}>
            <div><b>{r.person}</b><small>Episode {r.reference}</small>{r.delivery&&<small>Delivery {r.delivery}</small>}</div>
            <div><b>{stages[r.stage]}</b><small>{r.care}</small>{(r.completed||r.started)&&<small>{stamp((r.completed||r.started)!)}</small>}</div>
            <div><b data-visit={r.visit}>{r.visit==="—"?"No follow-up":r.visit}</b><small>{r.due?stamp(r.due):"—"}</small></div>
          </div>)}
        </div>}
        {rows.length>12&&<div className="wohead"><button type="button" disabled={!page} onClick={()=>go(page-1)}>Previous records</button>
          Page {page+1} of {Math.ceil(rows.length/12)}<button type="button" disabled={(page+1)*12>=rows.length} onClick={()=>go(page+1)}>Next records</button></div>}
      </>}
    </>}
  </section>
}
