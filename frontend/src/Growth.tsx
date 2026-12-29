import {useEffect,useState} from "react"

import {
  LineChart,
  Line,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
  CartesianGrid,
} from "recharts"

import type {Person} from "./PatientProfile"


const metrics = [
  ["birth_weight","Birth weight","g"],
  ["neonatal_weight","Neonatal weight","g"],
  ["weight","Body weight","kg"],
  ["height","Standing height","cm"],
  ["recumbent_length","Recumbent length","cm"],
  ["head_circumference","Head circumference","cm"],
  ["mid_upper_arm_circumference","Mid-upper arm circumference","cm"],
  ["waist_circumference","Waist circumference","cm"],
  ["body_mass_index","Recorded BMI","kg/m2"],
]


type Point = {
  id:string
  observed_at:string
  number_value:number|string|null
  unit:string
  missing_reason?:string
}


const fmt = (n:number) =>
  Number(n.toFixed(6)).toString()


const stamp = (n:number) =>
  new Date(n).toLocaleString()


function dayKey(n:number){

  const d = new Date(n)

  return [
    d.getFullYear(),
    String(d.getMonth()+1).padStart(2,"0"),
    String(d.getDate()).padStart(2,"0"),
  ].join("-")
}


export default function Growth({p}:{p:Person}){

  const [open,toggle] = useState(false)

  return (
    <>
      <button
        type="button"
        onClick={()=>toggle(true)}
      >
        Growth history
      </button>

      {open && (
        <Viewer
          key={p.id}
          p={p}
          close={()=>toggle(false)}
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

  const [i,choose] = useState(p.age===0 ? 1 : 2)
  const [version,reload] = useState(0)
  const [from,start] = useState("")
  const [to,end] = useState("")

  return (
    <dialog
      aria-label="Growth monitoring"
      ref={el=>{
        if(el && !el.open) el.showModal()
      }}
      onCancel={close}
      style={{
        margin:"auto",
        width:"min(940px,95vw)",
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

        <h2>Growth history</h2>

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
        Simulation only. Ward panel readings,
        revision 1. Dates and calendar ages
        use browser local time.
      </p>

      <div
        className="tool-row"
        style={{
          marginTop:20,
          marginBottom:20,
          gap:12,
          alignItems:"end",
        }}
      >

        <label>
          Measurement

          <select
            value={i}
            onChange={e=>choose(+e.target.value)}
          >
            {metrics.map(([code,name],j)=>(
              <option
                key={code}
                value={j}
              >
                {name}
              </option>
            ))}
          </select>

        </label>

        <label>
          From

          <input
            type="date"
            value={from}
            onChange={e=>start(e.target.value)}
          />

        </label>

        <label>
          Through

          <input
            type="date"
            value={to}
            onChange={e=>end(e.target.value)}
          />

        </label>

        <button
          type="button"
          onClick={()=>{
            start("")
            end("")
          }}
        >
          All dates
        </button>

        <button
          type="button"
          onClick={()=>reload(version+1)}
        >
          Refresh
        </button>

      </div>

      {from && to && from>to ? (

        <p role="alert">
          Choose an end date on or after
          the start date.
        </p>

      ) : (

        <Series
          key={i+"-"+version}
          p={p}
          metric={metrics[i]}
          from={from}
          to={to}
        />

      )}

    </dialog>
  )
}


function Series({
  p,
  metric,
  from,
  to,
}:{
  p:Person
  metric:string[]
  from:string
  to:string
}){

  const [code,name,unit] = metric

  const [rows,set] = useState<Point[]|null>(null)
  const [failed,fail] = useState(false)

  useEffect(()=>{

    const c = new AbortController()

    async function load(){

      const all = new Map<string,Point>()

      for(let page=1; ;page++){

        const r = await fetch(
          "/api/patients/"+p.id+
          "/readings/"+code+
          "/trends?revision=1&limit=200&page="+page,
          {
            signal:AbortSignal.any([
              c.signal,
              AbortSignal.timeout(15000),
            ]),
          }
        )

        if(!r.ok) throw Error()

        const d = await r.json()

        if(
          d.patient_id!==p.id ||
          !Array.isArray(d.points)
        ){
          throw Error()
        }

        for(const x of d.points){

          if(
            x.unit!==unit ||
            !Number.isFinite(Date.parse(x.observed_at)) ||
            (
              x.number_value!==null &&
              !Number.isFinite(Number(x.number_value))
            )
          ){
            throw Error()
          }

          all.set(x.id,x)
        }

        if(!d.has_next){

          if(all.size!==d.total){
            throw Error()
          }

          if(!c.signal.aborted){

            set(
              [...all.values()].sort(
                (a,b)=>
                  Date.parse(a.observed_at)-
                  Date.parse(b.observed_at)
              )
            )

          }

          return
        }

        if(!d.points.length) throw Error()

      }
    }

    load().catch(()=>{
      if(!c.signal.aborted) fail(true)
    })

    return ()=>c.abort()

  },[code,p.id,unit])


  if(failed){
    return (
      <p role="alert">
        Could not verify measurement history.
        Check the API and select Refresh.
      </p>
    )
  }

  if(!rows){
    return <p>Loading growth history...</p>
  }


  const data = rows.map(x=>({
    ...x,
    t:Date.parse(x.observed_at),
    v:x.number_value===null
      ? null
      : Number(x.number_value),
  })).filter(x=>{

    const day = dayKey(x.t)

    return (
      (!from || day>=from) &&
      (!to || day<=to)
    )
  })


  if(!data.length){

    return (
      <div
        style={{
          padding:24,
          border:"1px solid var(--edge)",
          borderRadius:14,
        }}
      >

        <h3>{name}</h3>

        <p>
          No recorded measurements
          in this date range.
        </p>

        <p>
          Record observations through
          the appropriate ward panel.
        </p>

      </div>
    )
  }


  const values = data.flatMap(
    x=>x.v===null ? [] : [x.v]
  )

  const last = values[values.length-1]
  const prev = values[values.length-2]


  function show(v:number){

    const primary =
      fmt(v)+" "+(unit==="kg/m2" ? "kg/m\u00b2" : unit)

    if(unit==="g"){
      return primary+" ("+fmt(v/1000)+" kg)"
    }

    if(unit==="kg"){
      return primary+" ("+fmt(v*1000)+" g)"
    }

    return primary
  }


  const birth = p.date_of_birth


  function age(t:number){

    const d = dayKey(t)

    const days =
      (Date.parse(d)-Date.parse(birth))/86400000

    const years =
      Number(d.slice(0,4))-
      Number(birth.slice(0,4))-
      Number(d.slice(5)<birth.slice(5))

    if(days<0) return "Before birth date"

    if(years<2){
      return days+" calendar days"
    }

    return years+" years"
  }


  const card = {
    padding:16,
    border:"1px solid var(--edge)",
    borderRadius:14,
    minWidth:0,
  }


  return (
    <>

      <h3>
        {name} / {unit==="kg/m2" ? "kg/m\u00b2" : unit}
      </h3>

      <div
        style={{
          display:"grid",
          gridTemplateColumns:
            "repeat(auto-fit,minmax(155px,1fr))",
          gap:12,
          marginTop:16,
          marginBottom:22,
        }}
      >

        <div style={card}>

          <p>Latest numeric value</p>

          <strong>
            {last===undefined
              ? "Unavailable"
              : show(last)}
          </strong>

        </div>

        <div style={card}>

          <p>Previous value</p>

          <strong>
            {prev===undefined
              ? "Unavailable"
              : show(prev)}
          </strong>

        </div>

        <div style={card}>

          <p>Change</p>

          <strong>
            {last!==undefined && prev!==undefined
              ? show(last-prev)
              : "Unavailable"}
          </strong>

          {last!==undefined &&
           prev!==undefined &&
           prev!==0 && (

            <p>
              {((last-prev)/prev*100).toFixed(2)}%
            </p>

          )}

        </div>

        <div style={card}>

          <p>Numeric readings</p>

          <strong>{values.length}</strong>

          <p>
            Missing / {data.length-values.length}
          </p>

        </div>

      </div>


      <div style={card}>

        <h3>Measurement trend</h3>

        {values.length<2 ? (

          <p>
            At least two numeric readings
            are needed for a trend.
          </p>

        ) : (

          <ResponsiveContainer
            width="100%"
            height={280}
          >

            <LineChart
              data={data}
              margin={{
                top:15,
                right:30,
                bottom:5,
                left:5,
              }}
            >

              <CartesianGrid
                stroke="currentColor"
                opacity={0.12}
              />

              <XAxis
                dataKey="t"
                type="number"
                domain={["dataMin","dataMax"]}
                tickFormatter={t=>
                  new Date(t).toLocaleString(
                    undefined,
                    {
                      day:"numeric",
                      month:"short",
                      hour:"2-digit",
                      minute:"2-digit",
                    }
                  )
                }
                minTickGap={36}
                stroke="currentColor"
              />

              <YAxis
                domain={["auto","auto"]}
                stroke="currentColor"
              />

              <Tooltip
                labelFormatter={t=>stamp(Number(t))}
                contentStyle={{
                  background:"var(--panel)",
                  color:"var(--ink)",
                  borderRadius:12,
                }}
              />

              <Line
                dataKey="v"
                name={name}
                unit={" "+unit}
                stroke="var(--mint)"
                strokeWidth={3}
                dot={{r:4}}
                activeDot={{r:6}}
                connectNulls={false}
                isAnimationActive={false}
              />

            </LineChart>

          </ResponsiveContainer>

        )}

      </div>


      <h3 style={{marginTop:24}}>
        Measurement history
      </h3>

      <p>
        Newest first. Calendar age is calculated
        from the recorded date of birth.
      </p>

      <div style={{overflowX:"auto"}}>

        <table style={{width:"100%"}}>

          <thead>

            <tr>
              <th>Recorded</th>
              <th>Calendar age</th>
              <th>Value</th>
            </tr>

          </thead>

          <tbody>

            {[...data].reverse().map(x=>(

              <tr key={x.id}>

                <td>{stamp(x.t)}</td>

                <td>{age(x.t)}</td>

                <td>
                  {x.v===null
                    ? x.missing_reason || "Missing"
                    : show(x.v)}
                </td>

              </tr>

            ))}

          </tbody>

        </table>

      </div>

      <p style={{marginTop:20}}>
        Recorded measurements only.
        No growth percentile, diagnostic
        interpretation or clinical recommendation.
      </p>

    </>
  )
}
