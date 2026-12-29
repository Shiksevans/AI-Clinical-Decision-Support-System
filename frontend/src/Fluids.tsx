import {useRef} from "react"
import {codes} from "./fluid"
import {
  useState,
  useEffect,
} from "react"

import {
  Bar,
  Line,
  ComposedChart,
  ResponsiveContainer,
  XAxis,
  YAxis,
  Tooltip,
  Legend,
  CartesianGrid,
} from "recharts"

import {
  balance,
  type Panel,
} from "./fluid"

import type {Person} from "./PatientProfile"


const label = (s:string) =>
  s.replaceAll("_"," ")


const stamp = (t:number) =>
  new Date(t).toLocaleString()


const local = (t:number) =>
  new Date(
    t-new Date(t).getTimezoneOffset()*60000
  ).toISOString().slice(0,23)


const ml = (n:number|null) =>
  n===null
    ? "Unavailable"
    : Number(n.toFixed(6))+" mL"


async function fetchPanels(
  id:string,
  signal:AbortSignal,
){

  const list:Panel[] = []

  for(let page=1; ;page++){

    const r = await fetch(
      "/api/patients/"+id+
      "/panels?limit=200&page="+page,
      {
        signal:AbortSignal.any([
          signal,
          AbortSignal.timeout(15000),
        ]),
      }
    )

    if(!r.ok) throw Error()

    const d = await r.json()

    if(
      d.patient_id!==id ||
      !Array.isArray(d.panels)
    ){
      throw Error()
    }

    list.push(...d.panels)

    if(!d.has_next){

      if(
        list.some(p=>p.patient_id!==id) ||
        list.length!==d.total ||
        new Set(list.map(p=>p.id)).size!==d.total
      ){
        throw Error()
      }

      return list
    }

    if(!d.panels.length) throw Error()

  }
}


export default function Fluids({p}:{p:Person}){

  const [open,set] = useState(false)

  return (
    <>
      <button
        type="button"
        onClick={()=>set(true)}
      >
        Feeding and fluids
      </button>

      {open && (
        <Viewer
          key={p.id}
          p={p}
          close={()=>set(false)}
        />
      )}
    </>
  )
}


function Viewer({
  p,
  close,
}:{
  p:Person
  close:()=>void
}){

  const [until,end] = useState(
    ()=>local(Date.now())
  )

  const [since,start] = useState(
    ()=>local(Date.now()-86400000)
  )

  const [hourly,group] = useState(false)

  const [version,refresh] = useState(0)

  const [panels,save] =
    useState<Panel[]|null>(null)

  const [error,fail] = useState(false)


  useEffect(()=>{

    const c = new AbortController()

    fetchPanels(p.id,c.signal)
      .then(data=>{
        if(!c.signal.aborted) save(data)
      })
      .catch(()=>{
        if(!c.signal.aborted) fail(true)
      })

    return ()=>c.abort()

  },[p.id,version])


  const a = Date.parse(since)
  const b = Date.parse(until)


  function report(){

    if(error){
      return (
        <p role="alert">
          History could not be verified.
          Refresh to retry.
        </p>
      )
    }

    if(!panels){
      return <p>Loading observation panels...</p>
    }

    if(!(a<b)){
      return (
        <p role="alert">
          Choose a valid start and end time.
        </p>
      )
    }

    let result

    try{

      result = balance(panels,a,b)

    }catch{

      return (
        <p role="alert">
          Invalid recording data.
          Review source observation panels.
        </p>
      )
    }


    const {
      rows,
      issues,
      input,
      output,
      net,
    } = result


    const bins = new Map<
      number,
      {
        t:number
        inML:number|null
        outML:number|null
        net:number
      }
    >()


    let running = 0

    if(!issues.length){

      for(const r of rows){

        if(r.index<0) continue

        const t = hourly
          ? Math.min(
              b,
              a+Math.ceil(
                (r.t-a)/3600000
              )*3600000
            )
          : r.t

        const item = bins.get(t) ?? {
          t,
          inML:null,
          outML:null,
          net:0,
        }

        const k = r.index<4
          ? "inML"
          : "outML"

        const n = Number(r.number_value)

        item[k] = (item[k]??0)+n

        running+=r.index<4?n:-n

        item.net = Number(
          running.toFixed(6)
        )

        bins.set(t,item)

      }
    }


    const series = [...bins.values()]


    if(!rows.length){

      return (
        <div
          style={{
            padding:24,
            marginTop:22,
            border:"1px solid var(--edge)",
            borderRadius:14,
          }}
        >

          <h3>No feeding or fluid records</h3>

          <p>
            No matching observations were
            recorded during this period.
          </p>

          <p>
            Choose an earlier start time
            or record a new ward panel.
          </p>

        </div>
      )
    }


    const feeding = rows.filter(
      r=>
        r.code==="feeding_method" ||
        r.code==="feeding_tolerance"
    )


    const cards = [
      {
        title:"Recorded intake",
        value:ml(input),
        color:"#25b9a4",
      },
      {
        title:"Recorded output",
        value:ml(output),
        color:"#879be8",
      },
      {
        title:"Recorded net balance",
        value:ml(net),
        color:"#d9a13f",
      },
      {
        title:"Fluid and feeding entries",
        value:String(rows.length),
        color:"#ae8af5",
      },
    ]


    return (
      <>

        {issues.length>0 && (

          <div
            role="alert"
            style={{
              padding:16,
              marginTop:18,
              border:"1px solid #d9a13f",
              borderRadius:12,
            }}
          >

            <h3>Totals withheld</h3>

            <p>
              Review the following
              documentation issues.
            </p>

            <ul>
              {issues.map(issue=>(
                <li key={issue}>
                  {label(issue)}
                </li>
              ))}
            </ul>

          </div>
        )}


        <div
          style={{
            display:"grid",
            gridTemplateColumns:
              "repeat(auto-fit,minmax(165px,1fr))",
            gap:12,
            marginTop:22,
            marginBottom:20,
          }}
        >

          {cards.map(card=>(

            <div
              key={card.title}
              style={{
                padding:16,
                border:"1px solid var(--edge)",
                borderTop:"3px solid "+card.color,
                borderRadius:14,
              }}
            >
              <p>{card.title}</p>

              <h3>
                {card.value}
              </h3>

            </div>

          ))}

        </div>


        <p>
          Recorded amounts only.
          Unreported volumes remain unknown.
          Rates and manually entered balances
          are excluded from calculated totals.
        </p>


        {series.length>0 && (

          <div
            style={{
              marginTop:20,
              padding:16,
              border:"1px solid var(--edge)",
              borderRadius:14,
            }}
          >

            <div
              className="tool-row"
              style={{
                justifyContent:"space-between",
                alignItems:"center",
              }}
            >

              <h3>Fluid balance trend</h3>

              <button
                type="button"
                onClick={()=>group(!hourly)}
              >
                {hourly
                  ? "Show individual events"
                  : "Group by hour"}
              </button>

            </div>

            <p>
              {hourly
                ? "One-hour windows from the selected start. Amounts assigned by end time. Empty windows omitted."
                : "Individual recording times. Events are equally spaced."}
            </p>


            <ResponsiveContainer
              width="100%"
              height={300}
            >

              <ComposedChart
                data={series}
                margin={{
                  top:18,
                  right:18,
                  bottom:8,
                  left:5,
                }}
              >

                <CartesianGrid
                  stroke="currentColor"
                  opacity={0.12}
                />

                <XAxis
                  dataKey="t"
                  tickFormatter={stamp}
                  minTickGap={40}
                  stroke="currentColor"
                />

                <YAxis
                  stroke="currentColor"
                />

                <Tooltip
                  labelFormatter={
                    x=>stamp(Number(x))
                  }
                  contentStyle={{
                    background:"var(--panel)",
                    color:"var(--ink)",
                    borderRadius:12,
                  }}
                />

                <Legend/>

                {input!==null && (

                  <Bar
                    dataKey="inML"
                    name="Intake (mL)"
                    fill="#21b9a6"
                    maxBarSize={36}
                    isAnimationActive={false}
                  />

                )}

                {output!==null && (

                  <Bar
                    dataKey="outML"
                    name="Output (mL)"
                    fill="#879be8"
                    maxBarSize={36}
                    isAnimationActive={false}
                  />

                )}

                {net!==null && (

                  <Line
                    dataKey="net"
                    name="Running recorded net (mL)"
                    stroke="#d58a32"
                    strokeWidth={3}
                    dot={{r:4}}
                    isAnimationActive={false}
                  />

                )}

              </ComposedChart>

            </ResponsiveContainer>

          </div>

        )}


        <div
          style={{
            marginTop:22,
            padding:16,
            border:"1px solid var(--edge)",
            borderRadius:14,
          }}
        >

          <h3>Feeding documentation</h3>

          {!feeding.length && (
            <p>
              No feeding method or tolerance
              recorded during this period.
            </p>
          )}

          {[...feeding].reverse().map((r,i)=>(

            <div
              key={i}
              style={{
                paddingBlock:12,
                borderBottom:"1px solid var(--edge)",
              }}
            >

              <strong>
                {label(r.code)}
              </strong>

              <p>
                {r.text_value ??
                  r.missing_reason ??
                  "Not recorded"}
              </p>

              <p>
                {stamp(r.t)} / {r.by}
              </p>

              {r.notes && <p>{r.notes}</p>}

            </div>

          ))}

        </div>


        <h3 style={{marginTop:24}}>
          Recording history
        </h3>

        <p>Newest first</p>

        <div style={{overflowX:"auto"}}>

          <table style={{width:"100%"}}>

            <thead>

              <tr>
                <th>Local time</th>
                <th>Entry</th>
                <th>Value</th>
                <th>Recorder</th>
              </tr>

            </thead>

            <tbody>

              {[...rows].reverse().map((r,i)=>(

                <tr key={i}>

                  <td>

                    {r.a!==r.t &&
                      stamp(r.a)+" to "}

                    {stamp(r.t)}

                  </td>

                  <td>{label(r.code)}</td>

                  <td>

                    {r.missing_reason ??
                      r.text_value ??
                      (
                        String(r.number_value)+
                        " "+r.unit
                      )}

                    {r.notes && (
                      <p>{r.notes}</p>
                    )}

                  </td>

                  <td>{r.by}</td>

                </tr>

              ))}

            </tbody>

          </table>

        </div>

      </>
    )
  }


  return (

    <dialog
      aria-label="Feeding and fluids"
      onCancel={close}
      ref={el=>{
        if(el && !el.open) el.showModal()
      }}
      style={{
        margin:"auto",
        width:"min(1000px,95vw)",
        maxHeight:"90dvh",
        overflow:"auto",
        background:"var(--panel)",
        color:"var(--ink)",
        padding:22,
        borderRadius:16,
      }}
    >

      <div
        className="tool-row"
        style={{
          justifyContent:"space-between",
          alignItems:"center",
        }}
      >

        <h2>Feeding and fluids</h2>

        <button
          type="button"
          onClick={close}
        >
          Close
        </button>

      </div>


      <h3>{p.full_name}</h3>

      <p>{p.medical_record_number}</p>

      <p>
        Simulation only. All ward settings.
        Local time. Start excluded and end included.
        Entries without a start time are treated
        as individual recording events.
      </p>


      <div
        className="tool-row"
        style={{
          marginTop:18,
          marginBottom:18,
        }}
      >

        {[1,8,12,24].map(h=>(

          <button
            type="button"
            key={h}
            onClick={()=>{

              const t = Date.now()

              start(local(t-h*3600000))
              end(local(t))

            }}
          >
            Last {h}h
          </button>

        ))}

        <button
          type="button"
          onClick={()=>{
            fail(false)
            save(null)
            refresh(version+1)
          }}
        >
          Refresh
        </button>

      </div>


      <div
        className="tool-row"
        style={{gap:14}}
      >

        <label>

          From

          <input
            type="datetime-local"
            step="0.001"
            value={since}
            onChange={e=>start(e.target.value)}
          />

        </label>

        <label>

          Through

          <input
            type="datetime-local"
            step="0.001"
            value={until}
            onChange={e=>end(e.target.value)}
          />

        </label>

      </div>



      <Entry
        p={p}
        done={t=>{

          start(local(t-86400000))

          end(local(t))

          fail(false)

          save(null)

          refresh(v=>v+1)

        }}
      />

      {report()}



      <p style={{marginTop:24}}>
        Fictional data only.
        No automatic treatment recommendations.
      </p>

    </dialog>
  )
}

const units:Record<string,string> = {
  urine_flow:"mL/h",
  infusion_rate:"mL/h",
  weight_adjusted_urine_flow:"mL/kg/h",
}


function Entry({
  p,
  done,
}:{
  p:Person
  done:(t:number)=>void
}){

  const [busy,setBusy] = useState(false)
  const [msg,say] = useState("")
  const [blocked,block] = useState(false)

  const lock = useRef(false)


  if(!p.is_active){
    return (
      <p>
        Inactive patient. Historical records only.
      </p>
    )
  }


  async function submit(form:HTMLFormElement){

    if(lock.current || blocked) return

    const f = new FormData(form)

    const val = (key:string) =>
      String(f.get(key)??"").trim()


    const t = val("end")
      ? Date.parse(val("end"))
      : Date.now()

    const a = val("start")
      ? Date.parse(val("start"))
      : t


    if(!val("by") || !val("setting")){

      return say(
        "Enter a recorder and hospital setting."
      )
    }


    if(
      !Number.isFinite(a+t) ||
      t>Date.now() ||
      (val("start") && a>=t) ||
      local(a).slice(0,10)<p.date_of_birth
    ){

      return say(
        "Check recording dates. The start must precede the end and cannot be before the birth date."
      )
    }


    const readings = []


    for(const code of [
      ...codes,
      ...Object.keys(units),
      "feeding_method",
      "feeding_tolerance",
    ]){

      const v = val(code)
      const reason = val("missing_"+code)

      if(!v && !reason) continue


      if(v && reason){

        return say(
          "Enter either a value or a missing reason for "+
          label(code)
        )
      }


      const text = code.startsWith("feeding_")


      if(
        !text &&
        v &&
        !/^\d{1,18}(\.\d{1,6})?$/.test(v)
      ){

        return say(
          "Use a nonnegative decimal with up to six decimal places for "+
          label(code)
        )
      }


      readings.push({

        code,

        revision:1,

        unit:text
          ? "-"
          : units[code]??"mL",

        subject_ref:"patient",

        interval_start:
          a<t && codes.includes(code)
            ? new Date(a).toISOString()
            : undefined,

        notes:val("notes") || undefined,

        ...(
          reason
            ? {missing_reason:reason}
            : text
              ? {text_value:v}
              : {number_value:v}
        ),

      })

    }


    if(!readings.length){

      return say(
        "Enter at least one measurement, feeding entry or missing reason."
      )
    }


    lock.current = true
    setBusy(true)

    say("Checking existing observations...")

    let sent = false


    try{

      const history = await fetchPanels(
        p.id,
        new AbortController().signal
      )


      for(const panel of history){

        const b = Date.parse(
          panel.observed_at
        )


        for(const r of panel.readings){

          if(
            r.subject_ref!=="patient" ||
            !readings.some(x=>x.code===r.code)
          ){
            continue
          }

          const s = r.interval_start
            ? Date.parse(r.interval_start)
            : b


          if(
            b===t ||
            (
              codes.includes(r.code) &&
              a<b &&
              s<t
            )
          ){

            return say(
              "Review an existing or overlapping "+
              label(r.code)+
              " at "+
              stamp(b)
            )
          }
        }
      }


      sent = true

      const response = await fetch(
        "/api/patients/"+p.id+"/panels",
        {
          method:"POST",
          redirect:"error",
          signal:AbortSignal.timeout(20000),

          headers:{
            "Content-Type":"application/json",
          },

          body:JSON.stringify({

            simulation_only:true,

            setting:val("setting"),

            recorded_by:val("by"),

            observed_at:
              new Date(t).toISOString(),

            readings,

          }),

        }
      )


      if(
        [404,409,422].includes(response.status)
      ){

        return say(
          "Save rejected. "+
          JSON.stringify(
            (await response.json()).detail
          )
        )
      }


      const data = await response.json()


      if(
        response.status!==201 ||
        !data.id ||
        data.patient_id!==p.id ||
        data.readings?.length!==readings.length
      ){

        throw Error()
      }


      form.reset()

      done(t)

      say(
        "Saved "+
        readings.length+
        " entries. Showing 24 hours ending at the recording."
      )


    }catch{

      if(sent) block(true)

      say(
        sent
          ? "Save unconfirmed. Refresh history and check before retrying."
          : "History unavailable. Nothing sent."
      )

    }finally{

      lock.current=false
      setBusy(false)

    }
  }


  return (

    <details
      style={{
        marginBlock:20,
        border:"1px solid var(--edge)",
        borderRadius:14,
        padding:16,
      }}
    >

      <summary
        style={{
          cursor:"pointer",
          fontWeight:700,
          color:"var(--mint)",
        }}
      >
        Record feeding and fluids
      </summary>


      <form
        onSubmit={e=>{
          e.preventDefault()
          e.stopPropagation()
          void submit(e.currentTarget)
        }}
      >

        <fieldset
          disabled={busy||blocked}
          style={{
            display:"grid",
            gap:14,
            marginTop:18,
          }}
        >

          <label>

            Recorded by *

            <input
              required
              name="by"
              maxLength={120}
              placeholder="Demo reviewer"
            />

          </label>


          <label>

            Hospital setting *

            <input
              required
              name="setting"
              maxLength={100}
              list="hospital-settings"
              placeholder="Choose or enter setting"
            />

          </label>


          <datalist id="hospital-settings">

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
              "Other",
            ].map(x=>(
              <option key={x} value={x}/>
            ))}

          </datalist>


          <label>

            Volume interval start (optional)

            <input
              type="datetime-local"
              name="start"
            />

          </label>


          <label>

            Recording or interval end
            (blank for now)

            <input
              type="datetime-local"
              name="end"
            />

          </label>


          <p>

            Fictional data only.
            Leave unused fields blank.
            Enter zero only when recorded.
            Count each volume once.

          </p>


          {Object.entries({

            "Feeding documentation":[
              "feeding_method",
              "feeding_tolerance",
            ],

            "Fluid intake":
              codes.slice(0,4),

            "Fluid output":
              codes.slice(4),

            "Rates and additional measurements":
              Object.keys(units),

          }).map(([title,keys])=>(

            <details
              key={title}
              style={{
                border:"1px solid var(--edge)",
                borderRadius:12,
                padding:14,
              }}
            >

              <summary
                style={{
                  fontWeight:600,
                  cursor:"pointer",
                }}
              >

                {title} ({keys.length})

              </summary>


              {keys.map(k=>(

                <div
                  key={k}
                  style={{
                    display:"grid",
                    gap:12,
                    gridTemplateColumns:
                      "repeat(auto-fit,minmax(180px,1fr))",
                    marginBlock:14,
                    paddingBottom:12,
                    borderBottom:
                      "1px solid var(--edge)",
                  }}
                >

                  <label
                    style={{
                      textTransform:"capitalize",
                    }}
                  >

                    {label(k)}{" "}

                    {k.startsWith("feeding_")
                      ? ""
                      : units[k]??"mL"}

                    <input
                      name={k}
                      maxLength={4000}
                      inputMode={
                        k.startsWith("feeding_")
                          ? "text"
                          : "decimal"
                      }
                      placeholder={
                        k.startsWith("feeding_")
                          ? "Enter documentation"
                          : "Enter value"
                      }
                      list={
                        k==="feeding_method"
                          ? "feed-options"
                          : undefined
                      }
                    />

                  </label>


                  <label>

                    Missing reason

                    <input
                      name={"missing_"+k}
                      maxLength={120}
                      placeholder="If unavailable"
                    />

                  </label>

                </div>

              ))}

            </details>

          ))}


          <datalist id="feed-options">

            {[
              "Breastfeeding",
              "Expressed breast milk",
              "Formula",
              "Oral",
              "Nasogastric tube",
              "Orogastric tube",
              "Gastrostomy",
              "Jejunostomy",
              "Mixed",
            ].map(x=>(
              <option key={x} value={x}/>
            ))}

          </datalist>


          <label>

            Notes for all entries

            <textarea
              name="notes"
              maxLength={3000}
              rows={3}
              placeholder="Optional fictional documentation"
            />

          </label>


          <button
            type="submit"
            style={{
              background:"var(--mint)",
              color:"#092522",
              fontWeight:700,
              padding:14,
              borderRadius:10,
            }}
          >

            {busy
              ? "Saving..."
              : "Save feeding and fluids"}

          </button>

        </fieldset>


        <p
          role="status"
          style={{
            marginTop:14,
          }}
        >

          {msg}

        </p>

      </form>

    </details>
  )
}
