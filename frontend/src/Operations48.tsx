import {Board50,useStock} from "./Stock50"
import {products} from "./Products50"
import {useState,useEffect,useRef} from "react"
import "./Operations48.css"
type Row={id:string;code:string;action:string;label:string;note:string;form:string;strength:string;unit:string;expiry:string;minimum:number;quantity:number;location:string;state:string;at:string;actor:string;cents:number;delta:number}
type Data={patient_id:string|null;simulation_only:boolean;version:number;today:string;lots:Row[];log:Row[];balance:number;claims:Record<string,number>;entries:Row[]}
const money=(v:number)=>"KES "+(v/100).toFixed(2)
const time=(s:string)=>new Date(s).toLocaleString("en-GB",{timeZone:"Africa/Nairobi",dateStyle:"medium",timeStyle:"short"})
async function read(pid?:string){
 const r=await fetch("/api/hospital/operations48"+(pid?"?patient_id="+encodeURIComponent(pid):""),{cache:"no-store"})
 const d:Data=await r.json()
 if(!r.ok||d.simulation_only!==true||d.patient_id!==(pid||null))throw Error()
 return d
}
export function Batch48({slot}:{slot:{agent:string;quantity:number;form?:string;dose_unit?:string}}){
 const data=useStock()
 if(!data)return <label>Stock unavailable · Retry shortly<select required name="batch"><option value="">Waiting for stock</option></select></label>
 const lots=data.lots.filter(l=>l.action==="Medicine"&&l.label.toLowerCase()===slot.agent.toLowerCase())
 const form=slot.form||"Unspecified",unit=slot.dose_unit||"demo units"
 const available=lots.filter(l=>l.expiry>=data.today&&l.quantity>0&&l.form===form&&Number(l.strength)===Number(slot.quantity)&&l.unit===unit).sort((a,b)=>a.expiry.localeCompare(b.expiry))
 return <label>Batch · {slot.agent} · {slot.quantity} {unit} · {form}
 {lots.length?<select key={available.map(l=>l.code).join(",")} name="batch" required defaultValue=""><option value="">{available.length?"Select one prepacked dose":"No matching stock"}</option>{available.map(l=><option key={l.code} value={l.code}>{l.code} · {l.quantity} left · expires {l.expiry} · {money(l.cents)}</option>)}</select>:<> <input name="batch" required maxLength={80}/><small>Unmanaged medicine. No automatic stock or charge.</small></>}</label>
}
const stock=["Medicine","Supply","Equipment","Restock","Issue supplies","Write off","Allocate","Return","Service","Release"]
const billing=["Charge","Payment","Claim","Insurer payment","Reject claim"]
export default function Operations48({pid,mrn,epoch=0}:{pid?:string;mrn?:string;epoch?:number}){
 const [on,show]=useState(false)
 return <section className="ops48"><button type="button" aria-expanded={on} onClick={()=>show(!on)}>{pid?"Billing & insurance":"Pharmacy stock · Supplies · Equipment"}</button>
 {on&&<Panel key={pid||"stock"} pid={pid} mrn={mrn} epoch={epoch}/>}</section>
}
function Panel({pid,mrn,epoch}:{pid?:string;mrn?:string;epoch:number}){
 const list=pid?billing:stock
 const [d,set]=useState<Data>(),[a,choose]=useState(list[0]),[code,pick]=useState(""),[q,search]=useState(""),[msg,say]=useState(""),[tick,bump]=useState(0),[busy,lock]=useState(false)
 const retry=useRef({body:"",key:""}),sending=useRef(false)
 useEffect(()=>{let live=true;read(pid).then(data=>{if(live)set(data)}).catch(()=>{if(live){set(undefined);say("Ledger unavailable. Check the running server.")}});return ()=>{live=false}},[pid,tick,epoch])
 const create=stock.slice(0,3).includes(a),claim=["Insurer payment","Reject claim"].includes(a)
 const lots=d?.lots.filter(l=>["Allocate","Return","Service","Release"].includes(a)?l.action==="Equipment":a==="Issue supplies"?l.action==="Supply":l.action!=="Equipment")||[]
 const keys=claim?Object.keys(d?.claims||{}):lots.map(l=>l.code)
 const role=a==="Medicine"||["Restock","Write off"].includes(a)&&lots.find(l=>l.code===code)?.action==="Medicine"?"Pharmacist":"Administrator"
 const pending=Object.values(d?.claims||{}).reduce((x,y)=>x+y,0)
 const entries=d?.entries||[]
 function print(){
 const win=window.open("","_blank")
 if(!win||!d)return
 const pre=win.document.createElement("pre")
 pre.style.whiteSpace="pre-wrap"
 pre.textContent=["WARDLIGHT · SIMULATION ONLY · EAT",mrn,"Patient statement",...entries.map(r=>[time(r.at),r.action,r.code,r.note,money(r.cents),"Balance change",money(r.delta)].join(" · ")),"Balance "+money(d.balance),"Pending claims "+money(pending)].join("\n")
 win.document.body.append(pre);win.focus();win.print()
 }
 async function submit(e:React.FormEvent<HTMLFormElement>){
 e.preventDefault()
 if(!d||sending.current)return
 const form=e.currentTarget,f=new FormData(form),token=String(f.get("token")||"").trim()
 f.delete("token")
 const body=JSON.stringify({...Object.fromEntries(f),quantity:Number(f.get("quantity")||1),minimum:Number(f.get("minimum")||0),action:a,simulation_only:true,patient_id:pid||null,version:d.version})
 if(body!==retry.current.body)retry.current={body,key:crypto.randomUUID()}
 lock(true);sending.current=true;say("")
 try{
 const r=await fetch("/api/hospital/operations48",{method:"POST",redirect:"error",headers:{"X-Ward-Key":token,"Content-Type":"application/json","Idempotency-Key":retry.current.key},body})
 const v=await r.json()
 if(!r.ok){say(typeof v.detail==="string"?v.detail:"Check the form.");return}
 if(!v.simulation_only||v.id!==retry.current.key)throw Error()
 window.dispatchEvent(new Event("stock50"));form.reset();pick("");set(undefined);bump(n=>n+1);say(a+" recorded.")
 }catch{say("Save unconfirmed. Retry unchanged or check history before repeating.")}finally{lock(false);sending.current=false}
 }
 return <div><p>Simulation only · {mrn||"Hospital inventory"} · EAT <button type="button" disabled={busy} onClick={()=>bump(t=>t+1)}>Refresh ledger</button></p>
 {d&&(pid?<><div className="totals48"><b>Balance {money(d.balance)}</b><span>Pending claims {money(pending)}</span><span>Unclaimed {money(d.balance-pending)}</span><button type="button" onClick={print}>Print statement</button></div>
 {Object.entries(d.claims).map(([k,v])=><p key={k}>{k} · Pending · {money(v)}</p>)}</>:<>
 <Board50 classes={products}/>
 <small>Ledger snapshot · Physical counts include expired packs. Use Availability above for live usable quantities.</small>
 <input placeholder="Find stock or equipment" value={q} onChange={e=>search(e.target.value)}/>
 <div className="list48">{d.lots.filter(l=>[l.label,l.code,l.action,l.location].join(" ").toLowerCase().includes(q.toLowerCase())).map(l=><div key={l.code}><b>{l.label} · {l.code}</b> · {l.action} · {l.location}
 {l.action==="Equipment"?<strong> · {l.state}</strong>:<> · {l.quantity} left {l.quantity<=l.minimum&&<strong> · Low stock</strong>} {l.expiry&&<span> · {l.expiry<d.today?"EXPIRED":"Expires"} {l.expiry}</span>}</>}
 {l.action==="Medicine"&&<p>{l.strength} {l.unit} · {l.form} · {money(l.cents)} per packed dose</p>}</div>)}</div>
 {!d.lots.length&&<p>No inventory registered.</p>}</>)}
 {d&&<><label>Transaction<select disabled={busy} value={a} onChange={e=>{choose(e.target.value);say("");pick("")}}>{list.map(k=><option key={k}>{k}</option>)}</select></label>
 {a==="Medicine"&&<p>Use the exact medicine name, form, dose quantity and unit shown on the dispense screen. Each pack represents one complete scheduled dose. Once registered, this medicine requires a matching stocked batch.</p>}
 <form key={a} onSubmit={submit}><fieldset disabled={busy}>
 <label>{a==="Medicine"?"RX- batch reference":"Reference"}{create||pid&&!claim?<input name="code" maxLength={40} required/>:<select name="code" required value={code} onChange={e=>pick(e.target.value)}><option value="">Select reference</option>{keys.map(k=><option key={k}>{k}</option>)}</select>}</label>
 {create&&<label>Item name<input name="label" required/></label>}
 {a==="Medicine"&&<><label>Product form<input name="form" required/></label><label>Dose quantity<input name="strength" required/></label><label>Dose unit<input name="unit" required/></label></>}
 {["Medicine","Supply"].includes(a)&&<><label>Expiry<input type="date" name="expiry" required={a==="Medicine"} min={d.today}/></label><label>Low stock level<input type="number" name="minimum" min="0" required defaultValue="0"/></label></>}
 {["Medicine","Supply","Restock","Issue supplies","Write off"].includes(a)&&<label>Quantity<input name="quantity" type="number" min="1" required/></label>}
 {(pid&&!claim||a==="Medicine")&&<label>{pid?"Amount":"Price per pack"} (KES)<input name="amount" type="number" min={pid?"0.01":"0"} step="0.01" required/></label>}
 <label>{pid?"Description / payer":"Location / reason"}<input name="note" required maxLength={240}/></label>
 <label>{role} training key<input name="token" type="password" autoComplete="off" required/></label>
 <label><span><input type="checkbox" required/> I reviewed this simulation entry.</span></label><button type="submit">Record {a.toLowerCase()}</button>
 </fieldset></form>
 <details><summary>Transaction history ({pid?entries.length:d.log.length})</summary>{(pid?entries:d.log).map((r,i)=><p key={i}>{time(r.at)} · {r.action} · {r.code} · {r.note} · {pid?money(r.cents):r.quantity} · {r.actor}</p>)}</details></>}
 <p role="status">{msg}</p></div>
}
