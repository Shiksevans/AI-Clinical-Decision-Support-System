import { loadCatalogue, type Def } from "./catalogue";
import Fluids from "./Fluids"
import Growth from "./Growth"

import {useRef,useState} from "react"



type Row = Def & {
  subject_ref:string;
  number_value?:number;
  text_value?:string;
  missing_reason?:string;
  observed_at:string;
}

type Panel={context?:Record<string,string>;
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


const childGroups = {

  "Development and function":
    "gross_motor_observation fine_motor_observation developmental_communication social_emotional_observation cognitive_play_observation caregiver_developmental_concerns",

  "Hydration observations":
    "oral_mucosa_appearance hydration_eye_appearance skin_turgor tear_production wet_nappy_count caregiver_hydration_observation",

  "Infant feeding and tubes":
    "breastfeeding_duration breast_attachment_observation suck_swallow_observation milk_feed_type feeding_tube_type feeding_tube_external_length",



  "Vital signs":
    "heart_rate respiratory_rate oxygen_saturation body_temperature systolic_bp diastolic_bp",

  "Growth":
    "weight height recumbent_length head_circumference mid_upper_arm_circumference waist_circumference body_mass_index",

  "Respiratory":
    "respiratory_effort breathing_pattern breath_sounds grunting retractions nasal_flaring apnoea airway_status peak_expiratory_flow",

  "Cardiovascular":
    "pulse_rate apical_pulse pulse_rhythm pulse_strength mean_arterial_pressure capillary_refill peripheral_perfusion cuff_size patient_position",

  "Neurological":
    "avpu consciousness seizure_activity left_pupil_response right_pupil_response paediatric_gcs_eye paediatric_gcs_verbal paediatric_gcs_motor",

  "Pain assessment":
    "pain_location pain_character pain_behavior pain_scale pain_numeric pain_faces pain_visual_analogue",

  "FLACC components":
    "flacc_face flacc_legs flacc_activity flacc_cry flacc_consolability",

  "Feeding and nutrition":
    "feeding_method feeding_tolerance oral_intake enteral_intake",

  "Hydration and fluids":
    "hydration oedema oral_intake enteral_intake iv_intake urine_output stool_output emesis drain_output fluid_balance",

  "Oxygen support":
    "supplemental_oxygen oxygen_device oxygen_flow fio2 oxygen_saturation",

  "Skin and mobility":
    "skin_colour skin_integrity wound_appearance mobility"

};

const childNotes = {

  caregiver_role:
    "Guardian or caregiver relationship",

  caregiver_report:
    "Caregiver observations",

  development:
    "Developmental observations",

  communication:
    "Communication and support needs",

  feeding_concerns:
    "Feeding concerns",

  mobility_support:
    "Mobility and assistance needs"

};

const groups = {

  "Thermal care":
    "incubator_air_temperature incubator_set_temperature incubator_humidity servo_temperature_setting temperature_probe_site thermal_support_device",

  "Jaundice and bilirubin":
    "total_serum_bilirubin transcutaneous_bilirubin conjugated_bilirubin unconjugated_bilirubin phototherapy_status phototherapy_device",

  "Respiratory events":
    "apnoea_event_duration event_lowest_heart_rate event_lowest_spo2 respiratory_event_description respiratory_event_intervention respiratory_event_recovery",

  "Breastfeeding and tubes":
    "breastfeeding_duration breast_attachment_observation suck_swallow_observation milk_feed_type feeding_tube_type feeding_tube_external_length",

  "Hydration observations":
    "oral_mucosa_appearance hydration_eye_appearance skin_turgor tear_production wet_nappy_count caregiver_hydration_observation",



  "Birth and growth":
    "birth_weight neonatal_weight recumbent_length head_circumference",

  "Vital signs":
    "heart_rate respiratory_rate body_temperature oxygen_saturation systolic_bp diastolic_bp",

  "Respiratory":
    "apnoea grunting retractions nasal_flaring respiratory_effort breathing_pattern",

  "Oxygen support":
    "preductal_spo2 postductal_spo2 supplemental_oxygen oxygen_device oxygen_flow fio2",

  "Apgar documentation":
    "minutes_after_birth apgar_appearance apgar_pulse apgar_grimace apgar_activity apgar_respiration",

  "Feeding":
    "feeding_method feeding_tolerance oral_intake enteral_intake emesis",

  "Fluid balance":
    "iv_intake urine_output stool_output drain_output fluid_balance",

  "Neurological":
    "neonatal_tone consciousness seizure_activity",
};


function displayUnit(code: string, u: string) {

  if (u === "umol/L") return "\u00b5mol/L";

  if (u === "Cel") return "\u00b0C";

  if (u === "-" || u === "1") return "";

  if (
    u === "/min" &&
    [
      "pulse_rate",
      "heart_rate",
      "fetal_heart_rate",
      "event_lowest_heart_rate",
      "ecg_ventricular_rate",
      "ecg_atrial_rate",
    ].includes(code)
  ) {
    return "bpm";
  }

  return u;
}


type WardProps = {
  p: import("./PatientProfile").Person;
  neonatal?: boolean;
}

export default function WardPanel({
  p,
  neonatal = false,
}: WardProps){

  return (
    <>
      <ObservationPanel
        p={p}
        neonatal={neonatal}
      />
      {!neonatal && <Growth p={p}/>}
      {!neonatal && <Fluids p={p}/>}

      {!neonatal &&
        Number.isInteger(p.age) &&
        p.age >= 0 &&
        p.age < 18 && (
          <ObservationPanel
            p={p}
            childMode
          />
        )}
    </>
  )
}

function ObservationPanel({
  p,
  childMode = false,
  neonatal = false,
}: {
  p: import("./PatientProfile").Person;
  childMode?: boolean;
  neonatal?: boolean;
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


const fixed = childMode
  ? "Paediatrics"
  : neonatal
    ? "Neonatal"
    : "";

const title = childMode
  ? "Paediatric observations"
  : neonatal
    ? "Neonatal observations"
    : "Ward panels";

const age = p.age_details?.chronological;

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
    const data=await get(base+"/panels?limit=20"+(fixed ? "&setting="+encodeURIComponent(fixed) : ""))
    if(data.patient_id!==p.id) throw Error()
    H(data.panels)
  }

  function launch(){
    dialog.current?.showModal()
    run(async()=>{
      D([])

      let definitions: Def[]

      try {
        definitions = await loadCatalogue(get)
      } catch {
        M(
          "Unable to load the complete measurement catalogue. " +
          "Check the connection and reopen this panel."
        )
        return
      }

      D(
        definitions.filter(
          item => item.ward_recordable === true
        )
      )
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
    >{title}</button>

    <dialog
      className="registration"
      ref={dialog}
      aria-label={title}
      onCancel={e=>{
        if(busy) e.preventDefault()
      }}
    >
      <div className="form-head">
        <h2>{p.full_name} / {title}</h2>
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


const context: Record<string,string> = {};

if (childMode) {

  for (const key of Object.keys(childNotes)) {

    const value = String(
      f.get(key) ?? ""
    ).trim();

    if (value) {
      context[key] = value;
    }

  }

}

if (neonatal) {

  for (const k of [
    "delivery",
    "multiple_birth",
    "birth_order",
  ]) {

    const v = String(
      f.get(k) ?? ""
    ).trim();

    if (v) context[k] = v;
  }
}

const body = {
  simulation_only:true,
  context,
  setting:fixed || f.get("setting"),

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
        defaultValue={fixed || "General ward"}
        disabled={!!fixed}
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


{fixed && (
  <>
    <div
      className="wide"
      style={{
        border:"1px solid var(--edge)",
        padding:16,
        borderRadius:14,
      }}
    >

      {childMode ? (
        <>
          <h2>Paediatric chart</h2>

          <p>
            {p.age === 0
              ? "Under 1 year"
              : p.age + " years"}
          </p>

          {p.age === 0 && age && (
            <p>
              {age.days == null
                ? age.calendar_days + " calendar days"
                : age.days + " completed days"}
            </p>
          )}

          <p>
            Fictional observations only.
            No automatic paediatric scoring.
          </p>

          <details
            style={{
              marginTop:14,
              marginBottom:16,
            }}
          >

            <summary>
              Development and caregiver information
            </summary>

            <div
              style={{
                display:"grid",
                gap:12,
                marginTop:14,
              }}
            >

              {Object.entries(childNotes).map(
                ([key,label]) => (

                  <label key={key}>

                    {label}

                    <input
                      name={key}
                      maxLength={120}
                      placeholder="Optional"
                    />

                  </label>

                )
              )}

            </div>

            <p>
              These notes are saved alongside
              at least one measurement.
            </p>

          </details>

        </>

      ) : (

        <>

          <h2>Neonatal chart</h2>

      <p>
        {age
          ? age.days == null
            ? age.calendar_days + " calendar days"
            : age.days + " completed days"
          : "Age details unavailable"}
      </p>

      {[
        [
          "At birth",
          p.age_details?.gestation,
        ],
        [
          "Postmenstrual",
          p.age_details?.postmenstrual,
        ],
        [
          "Corrected",
          p.age_details?.corrected,
        ],
      ].map(([label,v]) =>

        v && typeof v === "object" ? (

          <p key={String(label)}>
            {String(label)} /{" "}
            {v.weeks} weeks, {v.days} days
          </p>

        ) : null
      )}

              </>

      )}

      <p>
        Choose a group to add blank fields.
        Remove any that do not apply.
      </p>

      <div className="tool-row">

        {Object.entries(childMode ? childGroups : groups).map(
          ([name,codes]) => (

            <button
              type="button"
              key={name}
              disabled={!defs.length}
              onClick={() => {

                const selected = codes
                  .split(" ")
                  .map(
                    c => defs.find(d => d.code === c)
                  );

                if (selected.some(d => !d)) {
                  M("Catalogue incomplete for " + name);
                  return;
                }

                const add = selected.filter(
                  (d): d is Def =>
                    !!d &&
                    !items.some(
                      i => i.code === d.code
                    )
                );

                if (items.length + add.length > 200) {
                  M("Panel limit reached");
                  return;
                }

                I([
                  ...items,
                  ...add.map(d => ({
                    ...d,
                    key:serial.current++,
                  })),
                ]);

                M(
                  add.length
                    ? name + " added below"
                    : "Group already added"
                );
              }}
            >
              {name}
            </button>
          )
        )}

      </div>
    </div>

    {neonatal && (<details className="wide">

      <summary>
        Delivery and multiple birth details
      </summary>

      <label>
        Delivery description
        <input
          name="delivery"
          maxLength={120}
        />
      </label>

      <label>
        Birth plurality
        <input
          name="multiple_birth"
          placeholder="Singleton, twins, etc."
          maxLength={120}
        />
      </label>

      <label>
        Birth order
        <input
          type="number"
          min={1}
          name="birth_order"
        />
      </label>

    </details>)}
  </>
)}

<label>Category<select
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
                  key={JSON.stringify([d.code,d.revision])}
                  onClick={()=>
                    I([...items,{
                      ...d,
                      key:serial.current++
                    }])
                  }
                >
                  + {d.label} {displayUnit(d.code,d.unit)}
                </button>
              )}
            </div>

            {items.map(({key,label,kind,unit,code})=>
              <fieldset disabled={busy} key={key}>
                <legend>
                  {label} {displayUnit(code,unit)}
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


{Object.entries(x.context ?? {}).map(
  ([k,v]) => (
    <p key={k}>
      {k.replaceAll("_"," ")} / {v}
    </p>
  )
)}

{x.readings.map((r,i)=>
              <div key={i}>
                <p>
                  {r.code} ({r.subject_ref}) /{" "}
                  {r.missing_reason
                    ?"Missing: "+r.missing_reason
                    :r.number_value??r.text_value}
                  {" "}{displayUnit(r.code,r.unit)}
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
                  {" "}{displayUnit(v.code,v.unit)}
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
