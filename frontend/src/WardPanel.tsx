
import {useRef,useState} from "react"

type Def = {
  code:string;
  label:string;
  category:string;
  kind:string;
  unit:string;
  revision:number;
}

type Row = Def & {
  subject_ref:string;
  number_value?:number;
  text_value?:string;
  missing_reason?:string;
  observed_at:string;
}

type Panel = {
  id:string;
  patient_id:string;
  setting:string;
  recorded_by:string;
  observed_at:string;
  readings:Row[];
}

async function get(path:string){
  const r = await fetch("/api/"+path,{
    signal:AbortSignal.timeout(15000)
  })
  if(!r.ok) throw Error("HTTP "+r.status)
  return r.json()
}

export default function WardPanel({p}:{
  p:{id:string;full_name:string;is_active:boolean}
}){
  const dialog=useRef<HTMLDialogElement>(null)
  const locked=useRef(false)
  const serial=useRef(0)

  const [defs,D]=useState<Def[]>([])
  const [items,I]=useState<(Def & {key:number})[]>([])
  const [cat,C]=useState("")
  const [q,Q]=useState("")
  const [msg,M]=useState("")
  const [busy,B]=useState(false)
  const [stop,S]=useState(false)
  const [panels,H]=useState<Panel[]>([])
  const [points,T]=useState<Row[]>([])

  const base="patients/"+encodeURIComponent(p.id)

  const list=defs.filter(d=>
    (!cat || cat===d.category) &&
    (d.label+" "+d.code).toLowerCase()
      .includes(q.toLowerCase().trim())
  )

  async function run(fn:()=>Promise<void>){
    if(locked.current) return
    locked.current=true
    B(true)
    M("")
    try{
      await fn()
    }catch{
      M("Could not load data. Check FastAPI and retry.")
    }finally{
      locked.current=false
      B(false)
    }
  }

  async function history(){
    T([])
    H([])
    const data=await get(base+"/panels?limit=20")
    if(data.patient_id!==p.id) throw Error()
    H(data.panels)
  }

  function launch(){
    dialog.current?.showModal()
    run(async()=>{
      const data=await get("measurements/?limit=200")
      D(data.items)
      await history()
    })
  }

  const nums=points.flatMap(x=>
    x.number_value==null?[]:[Number(x.number_value)]
  )

  const min=Math.min(...nums)
  const max=Math.max(...nums)

  return <>
    <button
      type="button"
      className="primary"
      onClick={launch}
    >
      Ward panels
    </button>

    <dialog
      className="registration"
      ref={dialog}
      aria-label="Ward panels"
      onCancel={e=>{
        if(busy) e.preventDefault()
      }}
    >
      <div className="form-head">
        <h2>{p.full_name} / Ward panels</h2>
        <button
          type="button"
          disabled={busy}
          onClick={()=>dialog.current?.close()}
        >
          Close
        </button>
      </div>

      <div style={{padding:16,overflowWrap:"anywhere"}}>
        <p>
          Fictional data only. Separate from NEWS2,
          alerts and AI.
        </p>

        {busy && <p>Working...</p>}
        {msg && <p role="alert">{msg}</p>}

        {stop && <p>
          Save unconfirmed. Check history before
          trying again. Reload to unlock.
        </p>}

        {p.is_active && !stop &&
          <form
            style={{padding:0}}
            onSubmit={e=>{
              e.preventDefault()

              const form=e.currentTarget

              if(!items.length || busy) return

              const f=new FormData(form)

              try{
                const readings=items.map(
                  ({key,code,revision,unit,kind})=>{
                    const value=(k:string)=>
                      String(f.get(k+key)??"").trim()

                    const missing=value("reason")
                    const v=value("value")

                    if(Boolean(missing)===Boolean(v)){
                      throw Error(
                        "Enter either a value or a missing reason for "+code
                      )
                    }

                    return {
                      code,
                      revision,
                      unit,
                      subject_ref:value("subject"),
                      method:value("method")||null,
                      body_site:value("site")||null,
                      device:value("device")||null,
                      notes:value("notes")||null,
                      ...(missing
                        ? {missing_reason:missing}
                        : {[kind+"_value"]:v})
                    }
                  }
                )

                const time=f.get("time")

                const body={
                  simulation_only:true,
                  setting:f.get("setting"),
                  recorded_by:f.get("by"),
                  observed_at:time
                    ?new Date(String(time)).toISOString()
                    :undefined,
                  readings
                }

                run(async()=>{
                  try{
                    const r=await fetch(
                      "/api/"+base+"/panels",
                      {
                        method:"POST",
                        headers:{
                          "Content-Type":"application/json"
                        },
                        body:JSON.stringify(body),
                        signal:AbortSignal.timeout(20000),
                        redirect:"error"
                      }
                    )

                    const data=await r.json()

                    if([404,409,422].includes(r.status)){
                      M(JSON.stringify(data.detail))
                      return
                    }

                    if(!r.ok || !data.id ||
                       data.patient_id!==p.id){
                      throw Error()
                    }

                  }catch{
                    S(true)
                    return
                  }

                  I([])
                  C("")
                  Q("")
                  form.reset()
                  M("Panel saved.")

                  try{
                    await history()
                  }catch{
                    M("Saved. Refresh history to load records.")
                  }

                }).finally(()=>{
                  dialog.current?.scrollTo(0,0)
                })

              }catch(err){
                M(String(err))
                dialog.current?.scrollTo(0,0)
              }
            }}
          >

            <fieldset disabled={busy}>
              <label>
                Setting
                <select
                  name="setting"
                  onChange={e=>{
                    C(defs.some(
                      d=>d.category===e.target.value
                    )?e.target.value:"")
                    Q("")
                  }}
                >
                  {[
                    "General ward",
                    "Emergency",
                    "Outpatient",
                    "Paediatrics",
                    "Neonatal",
                    "Maternity",
                    "Critical care",
                    "Surgery",
                    "Palliative care",
                    "Other"
                  ].map(x=>
                    <option key={x}>{x}</option>
                  )}
                </select>
              </label>

              <label>
                Recorded by
                <input
                  name="by"
                  required
                  maxLength={120}
                />
              </label>

              <label className="wide">
                Local time (blank for now)
                <input
                  type="datetime-local"
                  name="time"
                />
              </label>

              <label>
                Category
                <select
                  value={cat}
                  onChange={e=>C(e.target.value)}
                >
                  <option value="">
                    All categories
                  </option>

                  {Array.from(
                    new Set(defs.map(d=>d.category))
                  ).map(c=>
                    <option key={c}>{c}</option>
                  )}
                </select>
              </label>

              <label>
                Search
                <input
                  type="search"
                  value={q}
                  onChange={e=>Q(e.target.value)}
                  onKeyDown={e=>{
                    if(e.key==="Enter")e.preventDefault()
                  }}
                />
              </label>
            </fieldset>

            <p>
              {list.length} of {defs.length} definitions.
              Select to add.
            </p>

            <div
              className="tool-row"
              style={{
                maxHeight:165,
                overflowY:"auto"
              }}
            >
              {list.map(d=>
                <button
                  type="button"
                  disabled={busy||items.length>=200}
                  key={d.code+d.revision}
                  onClick={()=>
                    I([...items,{
                      ...d,
                      key:serial.current++
                    }])
                  }
                >
                  + {d.label} {d.unit==="-"?"":d.unit}
                </button>
              )}
            </div>

            {items.map(({key,label,kind,unit})=>
              <fieldset disabled={busy} key={key}>
                <legend>
                  {label} {unit==="-"?"":unit}
                </legend>

                <label>
                  Value
                  <input
                    name={"value"+key}
                    type={kind==="number"?"number":"text"}
                    step="any"
                  />
                </label>

                <label>
                  Or missing reason
                  <input
                    name={"reason"+key}
                    maxLength={200}
                  />
                </label>

                <label>
                  Subject reference
                  <input
                    required
                    name={"subject"+key}
                    defaultValue="patient"
                  />
                </label>

                <button
                  type="button"
                  onClick={()=>
                    I(items.filter(x=>x.key!==key))
                  }
                >
                  Remove
                </button>

                <details className="wide">
                  <summary>More details</summary>

                  {["method","site","device","notes"].map(k=>
                    <label key={k}>
                      {k}
                      <input name={k+key}/>
                    </label>
                  )}
                </details>
              </fieldset>
            )}

            <button
              className="primary"
              disabled={busy||!items.length}
            >
              Save panel ({items.length})
            </button>

          </form>
        }

        <div className="tool-row">
          <button
            disabled={busy}
            onClick={()=>run(history)}
          >
            Refresh history
          </button>
          Latest 20 panels
        </div>

        {panels.map(x=>
          <details key={x.id}>
            <summary>
              {new Date(x.observed_at).toLocaleString()}
              {" / "}{x.setting}
              {" / "}{x.recorded_by}
            </summary>

            {x.readings.map((r,i)=>
              <div key={i}>
                <p>
                  {r.code} ({r.subject_ref}) /{" "}
                  {r.missing_reason
                    ?"Missing: "+r.missing_reason
                    :r.number_value??r.text_value}
                  {" "}{r.unit==="-"?"":r.unit}
                </p>

                {r.unit!=="-" &&
                  <button
                    disabled={busy}
                    onClick={()=>run(async()=>{
                      T([])

                      const data=await get(
                        base+"/readings/"+
                        encodeURIComponent(r.code)+
                        "/trends?limit=50&revision="+
                        r.revision+
                        "&subject_ref="+
                        encodeURIComponent(r.subject_ref)
                      )

                      T(data.points)
                    })}
                  >
                    View trend below
                  </button>
                }
              </div>
            )}
          </details>
        )}

        {points.length>0 &&
          <div>
            <h2>
              {points[0].code} / {points[0].subject_ref}
            </h2>

            <p>Latest 50 or fewer, oldest first</p>

            {points.map((v,i)=>
              <div key={i}>
                <p>
                  {new Date(v.observed_at).toLocaleString()}
                  {" / "}
                  {v.number_value??v.missing_reason}
                  {" "}{v.unit}
                </p>

                {v.number_value!=null &&
                  <meter
                    style={{width:"100%"}}
                    min={Math.min(0,min)}
                    max={Math.max(1,max)}
                    value={Number(v.number_value)}
                  />
                }
              </div>
            )}
          </div>
        }
      </div>
    </dialog>
  </>
}
