export const codes = [
  "oral_intake",
  "iv_intake",
  "enteral_intake",
  "blood_products",
  "urine_output",
  "stool_output",
  "emesis",
  "drain_output",
  "estimated_blood_loss",
]


export type Reading = {
  code:string
  unit:string
  revision:number
  subject_ref:string
  interval_start?:string|null
  number_value?:number|string|null
  missing_reason?:string|null
  text_value?:string|null
  notes?:string|null
}


export type Panel = {
  id:string
  patient_id:string
  observed_at:string
  recorded_by:string
  readings:Reading[]
}


export function balance(
  panels:Panel[],
  start:number,
  end:number,
){

  if(
    !Number.isFinite(start) ||
    !Number.isFinite(end) ||
    start>=end
  ){
    throw Error("Invalid reporting window")
  }

  const patients = new Set(
    panels.map(p=>p.patient_id)
  )

  if(patients.size>1){
    throw Error("Multiple patients detected")
  }

  const supported = [
    ...codes,
    "feeding_method",
    "feeding_tolerance",
    "fluid_balance",
    "urine_flow",
    "infusion_rate",
    "weight_adjusted_urine_flow",
  ]


  const rows = panels.flatMap(
    p=>p.readings.filter(
      r=>
        r.subject_ref==="patient" &&
        supported.includes(r.code)
    ).map(r=>{

      const t = Date.parse(p.observed_at)

      const a = r.interval_start
        ? Date.parse(r.interval_start)
        : t

      if(
        !Number.isFinite(t+a) ||
        a>t
      ){
        throw Error("Invalid observation time")
      }

      return {
        ...r,
        t,
        a,
        by:p.recorded_by,
        id:p.id,
        index:codes.indexOf(r.code),
      }

    })
  ).filter(
    r=>
      r.t>start &&
      (r.a<end || r.t===end)
  ).sort(
    (x,y)=>x.t-y.t
  )


  const volumes = rows.filter(
    r=>r.index>=0
  )

  const issues = new Set<string>()

  let input = 0
  let output = 0
  let ins = 0
  let outs = 0

  const events = new Map<
    number,
    {
      t:number
      inML:number
      outML:number
    }
  >()

  const last = new Map<string,number>()


  for(const r of volumes){

    if(r.a<start || r.t>end){
      issues.add(
        "Interval crosses the selected window"
      )
    }

    if(r.a===r.t && r.interval_start){
      issues.add("Zero duration interval")
    }

    const prior = last.get(r.code)

    if(
      prior!==undefined &&
      (
        r.a<prior ||
        r.t===prior
      )
    ){
      issues.add(
        "Overlapping or duplicate "+r.code
      )
    }

    last.set(r.code,r.t)

    const n = Number(r.number_value)

    if(
      r.missing_reason ||
      r.number_value==null ||
      String(r.number_value).trim()==="" ||
      !Number.isFinite(n) ||
      n<0 ||
      r.unit!=="mL" ||
      r.revision!==1
    ){

      issues.add(
        "Missing or invalid "+r.code
      )

      continue
    }

    const event = events.get(r.t) ?? {
      t:r.t,
      inML:0,
      outML:0,
    }

    if(r.index<4){

      input+=n
      ins++
      event.inML+=n

    }else{

      output+=n
      outs++
      event.outML+=n

    }

    events.set(r.t,event)
  }


  let running = 0

  const series = [...events.values()].map(e=>{

    running+=e.inML-e.outML

    return {
      ...e,
      net:running,
    }
  })


  const ok = issues.size===0

  return {

    rows,

    issues:[...issues],

    input:
      ok && ins
        ? input
        : null,

    output:
      ok && outs
        ? output
        : null,

    net:
      ok && ins && outs
        ? input-output
        : null,

    series:
      ok ? series : [],

  }
}
