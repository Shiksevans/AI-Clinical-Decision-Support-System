import Maternity from "./Maternity";
import WardPanel from "./WardPanel";
import { useEffect, useState, useRef, type FormEvent } from "react";
import type { Person } from "./PatientProfile";

const vitals = {
  heart_rate: "Pulse (bpm)",
  respiratory_rate: "Breaths/min",
  oxygen_saturation: "SpO₂ (%)",
  systolic_bp: "Systolic (mmHg)",
  diastolic_bp: "Diastolic (mmHg)",
  temperature_c: "Temperature (°C)",
};
const tabs = {
  observations: "Vital signs",
  "news2/history": "NEWS2 trends",
  alerts: "Alerts",
};
type Tab = keyof typeof tabs;
type Row = Record<string, unknown>;

type EligibilitySnapshot = {
  id: string;
  observation_id: string;
  age_years: number | null;
  calendar_days: number | null;
  population: string;
  setting: string | null;
  supported_setting: boolean | null;
  eligible_adult_demo: boolean;
  pregnant: boolean | null;
  postpartum: boolean | null;
  patient_active: boolean;
  ai_model_population_confirmed: boolean;
  documentation_eligible: boolean;
  adult_alerts_eligible: boolean;
  news2_eligible: boolean;
  ai_eligible: boolean;
  exclusion_reasons: Record<string, string[]>;
  policy_version: string;
  simulation_only: boolean;
  evaluated_at: string;
};

type SavedAssessment = {
  context: EligibilitySnapshot | null;
  news2_saved: boolean;
  ai_saved: boolean;
  saved_alert_count: number;
};

function historicalLabel(value: string) {
  return value
    .replaceAll("_", " ")
    .toLowerCase()
    .replace(/^./, c => c.toUpperCase());
}

function historicalYesNo(value: boolean | null) {
  if (value === true) return "Yes";
  if (value === false) return "No";
  return "Unknown";
}

function HistoricalAssessmentView({
  value,
}: {
  value: unknown;
}) {
  if (!value || typeof value !== "object") {
    return (
      <p>
        Historical assessment information unavailable.
      </p>
    );
  }

  const saved = value as SavedAssessment;
  const c = saved.context;

  const card = {
    padding: 12,
    border: "1px solid var(--edge)",
    borderRadius: 12,
    marginTop: 10,
    overflowWrap: "anywhere" as const,
  };

  const grid = {
    display: "grid",
    gridTemplateColumns:
      "repeat(auto-fit, minmax(min(155px, 100%), 1fr))",
    gap: 12,
  };

  const age = c
    ? c.age_years === 0 && c.calendar_days != null
      ? `${c.calendar_days} calendar days`
      : c.age_years != null
        ? `${c.age_years} years`
        : c.calendar_days != null
          ? `${c.calendar_days} calendar days`
          : "Unknown"
    : "Unavailable";

  const fields: [string, string][] = c
    ? [
        ["Age at recording", age],
        ["Population", historicalLabel(c.population)],
        ["Hospital setting", c.setting ?? "Unknown"],
        ["Pregnancy", historicalYesNo(c.pregnant)],
        ["Postpartum", historicalYesNo(c.postpartum)],
        [
          "Supported setting",
          historicalYesNo(c.supported_setting),
        ],
        [
          "Adult demo confirmed",
          historicalYesNo(c.eligible_adult_demo),
        ],
        [
          "Patient active at evaluation",
          historicalYesNo(c.patient_active),
        ],
        [
          "Documentation eligible",
          historicalYesNo(c.documentation_eligible),
        ],
        [
          "AI population confirmed",
          historicalYesNo(c.ai_model_population_confirmed),
        ],
      ]
    : [];

  const sections = [
    {
      title: "NEWS2",
      eligible: c?.news2_eligible,
      evidence: saved.news2_saved
        ? "Saved assessment available"
        : "No saved assessment",
      reasons: c?.exclusion_reasons?.news2 ?? [],
    },
    {
      title: "Adult alerts",
      eligible: c?.adult_alerts_eligible,
      evidence: `${saved.saved_alert_count} saved alerts`,
      reasons: c?.exclusion_reasons?.adult_alerts ?? [],
    },
    {
      title: "AI assessment",
      eligible: c?.ai_eligible,
      evidence: saved.ai_saved
        ? "Saved assessment available"
        : "No saved assessment",
      reasons: c?.exclusion_reasons?.ai_assessment ?? [],
    },
  ];

  return (
    <details style={card}>
      <summary
        style={{
          cursor: "pointer",
          fontWeight: 700,
        }}
      >
        Assessment history
        {" / "}
        {c
          ? historicalLabel(c.population)
          : "No recorded context"}
      </summary>

      <p>
        Simulation only. Eligibility reflects the original
        evaluation. Saved results reflect available records.
      </p>

      {!c && (
        <div style={card}>
          <strong>Historical context unavailable</strong>
          <p>
            No eligibility snapshot is stored for this observation.
            Previous eligibility cannot be established.
          </p>
        </div>
      )}

      {c && (
        <>
          <h4>Original assessment context</h4>

          <div style={grid}>
            {fields.map(([label, text]) => (
              <div key={label}>
                <small>{label}</small>
                <div><strong>{text}</strong></div>
              </div>
            ))}
          </div>

          {(c.exclusion_reasons?.documentation ?? [])
            .map(reason => (
              <p key={reason}>
                Documentation / {historicalLabel(reason)}
              </p>
            ))}
        </>
      )}

      <h4>Scoring and saved results</h4>

      {sections.map(section => (
        <div
          key={section.title}
          style={{
            ...card,
            borderLeft:
              section.eligible === true
                ? "4px solid #26bda6"
                : section.eligible === false
                  ? "4px solid #dfa747"
                  : "4px solid #8494ad",
          }}
        >
          <strong>{section.title}</strong>

          <p>
            {section.eligible === true
              ? "Eligible at evaluation"
              : section.eligible === false
                ? "Ineligible at evaluation"
                : "Eligibility unknown"}
          </p>

          <p>{section.evidence}</p>

          {section.reasons.length > 0 && (
            <>
              <small>Recorded exclusion reasons</small>
              <ul>
                {section.reasons.map((reason, index) => (
                  <li key={`${reason}-${index}`}>
                    {historicalLabel(reason)}
                  </li>
                ))}
              </ul>
            </>
          )}
        </div>
      ))}

      <p>
        A missing result does not establish whether scoring
        was requested. Zero saved alerts does not establish
        whether alert rules were evaluated.
      </p>

      {c && (
        <details style={card}>
          <summary style={{ cursor: "pointer" }}>
            Audit information
          </summary>

          <p>Policy version / {c.policy_version}</p>

          <p>
            Evaluated /{" "}
            {new Date(c.evaluated_at).toLocaleString()}
          </p>

          <p>Context ID / {c.id}</p>
          <p>Observation ID / {c.observation_id}</p>

          <p>
            Simulation only /{" "}
            {historicalYesNo(c.simulation_only)}
          </p>
        </details>
      )}
    </details>
  );
}


function VitalReadingCards({
  record,
}: {
  record: Row;
}) {
  const consciousness: Record<string, string> = {
    A: "Alert",
    C: "New confusion",
    V: "Responds to voice",
    P: "Responds to pain",
    U: "Unresponsive",
  };

  function display(value: unknown) {
    if (
      value === null ||
      value === undefined ||
      value === ""
    ) {
      return "Not recorded";
    }

    return String(value);
  }

  const oxygen =
    record.supplemental_oxygen === true
      ? "Yes"
      : record.supplemental_oxygen === false
        ? "No"
        : "Not recorded";

  const awareness =
    consciousness[String(record.consciousness)]
    ?? display(record.consciousness);

  const measurements = [
    {
      name: "Heart rate",
      value: record.heart_rate,
      unit: "bpm",
    },
    {
      name: "Respiratory rate",
      value: record.respiratory_rate,
      unit: "breaths/min",
    },
    {
      name: "Oxygen saturation",
      value: record.oxygen_saturation,
      unit: "%",
    },
    {
      name: "Systolic BP",
      value: record.systolic_bp,
      unit: "mmHg",
    },
    {
      name: "Diastolic BP",
      value: record.diastolic_bp,
      unit: "mmHg",
    },
    {
      name: "Temperature",
      value: record.temperature_c,
      unit: "\u00b0C",
    },
  ];

  return (
    <div className="wl-vital-display">
      <div className="wl-vital-grid">
        {measurements.map(item => (
          <div
            className="wl-vital-card"
            key={item.name}
          >
            <small>{item.name}</small>

            <div className="wl-vital-value">
              <strong>{display(item.value)}</strong>

              {item.value != null && item.value !== "" && (
                <small>{item.unit}</small>
              )}
            </div>
          </div>
        ))}
      </div>

      <div className="wl-vital-context">
        <div>
          <small>Supplemental oxygen</small>
          <strong>{oxygen}</strong>
        </div>

        <div>
          <small>Consciousness</small>
          <strong>{awareness}</strong>
        </div>
      </div>

      {typeof record.notes === "string" &&
        record.notes.trim() !== "" && (
          <div className="wl-vital-notes">
            <small>Observation notes</small>
            <p>{record.notes}</p>
          </div>
        )}
    </div>
  );
}

function Records({
  url,
  tab,
  id,
  ack,
}: {
  url: string;
  tab: Tab;
  id: string;
  ack: (r: Row) => void;
}) {
  const [rows, set] = useState<Row[]>();
  const [error, fail] = useState("");
  useEffect(() => {
    let active = true;
    fetch(url + "/" + tab, { signal: AbortSignal.timeout(12000) })
      .then(async (res) => {
        if (!res.ok) throw Error("HTTP " + res.status);
        const data = await res.json();
        const list = Array.isArray(data)
          ? data
          : (data?.observations ??
            data?.assessments ??
            data?.alerts ??
            data?.items ??
            data?.history ??
            data?.results);
        if (
          !Array.isArray(list) ||
          (data.patient_id && data.patient_id !== id) ||
          list.some(
            (r) =>
              !r ||
              typeof r !== "object" ||
              (r.patient_id && r.patient_id !== id),
          )
        )
          throw Error("Unexpected patient history format");
        if (active) set(list);
      })
      .catch((e) => {
        if (active) fail(e.message);
      });
    return () => {
      active = false;
    };
  }, [url, tab, id]);
  if (error) return <p role="alert">History unavailable · {error}</p>;
  if (!rows) return <p>Loading…</p>;
  if (!rows.length) return <p>No records returned.</p>;
  return (
    <div className="records">
      <div className="wl-history-intro">
        <strong>Recent records</strong>
        <small>
          First page / {rows.length} displayed
        </small>
      </div>
      {rows.map((r, i) => {
        const score = r.total_score ?? r.news2_score ?? r.score;
        const time = r.recorded_at ?? r.assessed_at ?? r.created_at;
        return (
          <article
            className="wl-history-record"
            key={String(r.id ?? i)}
          >
            <p>
              {time
                ? new Date(String(time)).toLocaleString()
                : "Time unavailable"}
            </p>
            {tab === "observations" ? (
              <>
                <VitalReadingCards record={r} />

                <HistoricalAssessmentView
                  value={r.historical_assessment}
                />
              </>
            ) : tab === "alerts" ? (
              <>
                <b>
                  {String(r.title ?? "Alert")} · {String(r.severity ?? "")} ·{" "}
                  {String(r.status ?? "")}
                </b>
                <p>{String(r.explanation ?? "")}</p>
                {r.status === "OPEN" && typeof r.id === "string" && (
                  <button type="button" onClick={() => ack(r)}>
                    Acknowledge
                  </button>
                )}
              </>
            ) : (
              <>
                <b>NEWS2 {String(score ?? "Unavailable")}</b>{" "}
                {typeof score === "number" && (
                  <meter
                    aria-label="NEWS2 score"
                    min={0}
                    max={20}
                    value={score}
                  />
                )}
                <p>{String(r.risk_level ?? r.risk_category ?? "")}</p>
              </>
            )}
          </article>
        );
      })}
    </div>
  );
}
const fields = [
  "first_name",
  "last_name",
  "date_of_birth",
  "sex",
  "phone_number",
  "blood_group",
  "allergies",
  "medical_history",
] as const;
function Edit({ p }: { p: Person }) {
  return (
    <fieldset>
      {fields.map((k, i) => (
        <label key={k}>
          {k.replaceAll("_", " ")}
          {k === "sex" || k === "blood_group" ? (
            <select name={k} defaultValue={p[k] ?? ""}>
              {(k === "sex"
                ? ["Male", "Female", "Other", "Unknown"]
                : ["", "A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-"]
              ).map((v) => (
                <option key={v} value={v}>
                  {v || "Not recorded"}
                </option>
              ))}
            </select>
          ) : i >= 6 ? (
            <textarea
              name={k}
              defaultValue={p[k] ?? ""}
              maxLength={i === 6 ? 2000 : 5000}
            />
          ) : (
            <input
              type={i === 2 ? "date" : "text"}
              required={i < 3}
              maxLength={100}
              pattern={i === 4 ? "[+]?[0-9]{7,15}" : undefined}
              name={k}
              defaultValue={p[k] ?? ""}
            />
          )}
        </label>
      ))}
    </fieldset>
  );
}
function flag(
  f:FormData,
  key:string,
){

  const v = f.get(key)

  return v==="yes"
    ? true
    : v==="no"
      ? false
      : null
}


function outcome(data:unknown){

  if(!data || typeof data!=="object"){

    return (
      "Observation saved. " +
      "Assessment status unavailable."
    )
  }

  const d = data as Record<string,unknown>

  const reasons =
    d.exclusions as Record<string,string[]>|undefined


  const describe = (
    key:string,
    ok:string,
    group:string,
  )=>{

    if(d[key]===true) return ok

    const why = reasons?.[group]

    return Array.isArray(why) && why.length

      ? "withheld (" +
        why.map(
          x=>String(x)
            .replaceAll("_"," ")
            .toLowerCase()
        ).join(", ") +
        ")"

      : d[key]===false
        ? "not requested"
        : "unknown"
  }


  return [

    "Observation saved",

    "Alerts: " +
      describe(
        "alerts_evaluated",
        "rules evaluated",
        "adult_alerts",
      ),

    "NEWS2: " +
      describe(
        "news2_generated",
        "generated",
        "news2",
      ),

    "AI: " +
      describe(
        "ai_generated",
        "generated",
        "ai_assessment",
      ),

    "Policy: " +
      String(d.policy??"unknown"),

  ].join(" | ")
}


function Context({p}:{p:Person}){

  const [setting,setSetting] = useState("")

  const [preg,setPreg] = useState("")

  const [post,setPost] = useState("")

  const [opt,setOpt] = useState(false)

  const [news,setNews] = useState(false)

  const [health,setHealth] = useState(
    "Checking availability..."
  )


  useEffect(()=>{

    const c = new AbortController()

    fetch(
      "/api/ai/health",
      {
        signal:AbortSignal.any([
          c.signal,
          AbortSignal.timeout(10000),
        ]),
      }
    )

    .then(async r=>{

      if(!r.ok) throw Error()

      const result = await r.json()

      if(!c.signal.aborted){

        setHealth(
          result.status==="ok"
            ? "Available"
            : "Unconfirmed"
        )
      }
    })

    .catch(()=>{

      if(!c.signal.aborted){

        setHealth(
          "Unavailable or unreachable"
        )
      }
    })

    return ()=>c.abort()

  },[])


  function reset(){

    setOpt(false)
    setNews(false)

  }


  const valid =
    Number.isInteger(p.age) &&
    p.age>=0

  const adult =
    valid && p.age>=18

  const age =
    !valid
      ? "Age unknown"
      : p.age===0
        ? "Under one year"
        : p.age+" years"


  const reason =

    !adult

      ? "Outside confirmed adult demo age"

      : setting!=="General ward"

        ? "Only General ward is enabled for this simulation"

        : preg!=="no"

          ? "Pregnancy is present or unknown"

          : post!=="no"

            ? "Postpartum status is present or unknown"

            : ""


  const enabled = !reason && opt


  return (

    <section
      className="wide"
      style={{
        border:"1px solid var(--edge)",
        padding:16,
        borderRadius:14,
        display:"grid",
        gap:12,
      }}
    >

      <h3>Assessment context</h3>

      <strong>

        {p.full_name} / {age} / {
          adult
            ? "Adult demo age"
            : valid
              ? "Paediatric"
              : "Unclassified"
        }

      </strong>


      <label>

        Hospital setting

        <select
          name="setting"
          value={setting}
          onChange={e=>{

            reset()

            setSetting(e.target.value)

          }}
        >

          <option value="">
            Unknown
          </option>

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

            <option
              key={x}
            >
              {x}
            </option>

          ))}

        </select>

      </label>


      {adult && (

        <>

          <label>

            Pregnancy status

            <select
              name="pregnant"
              value={preg}
              onChange={e=>{

                reset()

                setPreg(e.target.value)

              }}
            >

              <option value="">
                Unknown
              </option>

              <option value="yes">
                Yes
              </option>

              <option value="no">
                No
              </option>

            </select>

          </label>


          <label>

            Postpartum status

            <select
              name="postpartum"
              value={post}
              onChange={e=>{

                reset()

                setPost(e.target.value)

              }}
            >

              <option value="">
                Unknown
              </option>

              <option value="yes">
                Yes
              </option>

              <option value="no">
                No
              </option>

            </select>

          </label>

        </>

      )}


      <div
        aria-live="polite"
        style={{
          padding:12,
          borderRadius:10,
          border:"1px solid var(--edge)",
          borderLeft:
            "4px solid "+
            (reason?"#d6a24c":"#20b89e"),
        }}
      >

        <strong>
          {reason
            ? "Adult scoring withheld"
            : "Assessment context confirmed"}
        </strong>

        <p>
          {reason ||
            "Context supports optional adult simulation rules."}
        </p>

      </div>


      <label>

        <input
          type="checkbox"
          name="adult"
          disabled={!!reason}
          checked={enabled}
          onChange={e=>{

            setOpt(e.target.checked)

            setNews(false)

          }}
        />

        Confirm adult demo eligibility
        and evaluate alert rules

      </label>


      <label>

        <input
          type="checkbox"
          name="news"
          disabled={!enabled}
          checked={enabled && news}
          onChange={e=>
            setNews(e.target.checked)
          }
        />

        Calculate NEWS2 using Scale 1

      </label>


      <div
        style={{
          padding:12,
          border:"1px solid var(--edge)",
          borderRadius:10,
        }}
      >

        <strong>AI assessment</strong>

        <p>
          Model resources / {health}
        </p>

        <label>

          <input
            type="checkbox"
            disabled
          />

          AI scoring unavailable.
          No model approved for patient observations.

        </label>

      </div>


      <small>

        Simulation only. You can save
        measurements without scoring.
        The server verifies eligibility
        at submission.

      </small>

    </section>

  )
}


function Observe({ p }: { p: Person }) {
  return (
    <fieldset>
      {Object.entries(vitals).map(([k, label]) => (
        <label key={k}>
          {label}
          <input
            name={k}
            required
            type="number"
            min={k === "temperature_c" ? 0.1 : 0}
            max={
              k === "temperature_c"
                ? 99.9
                : k === "oxygen_saturation"
                  ? 100
                  : undefined
            }
            step={k === "temperature_c" ? 0.1 : 1}
          />
        </label>
      ))}
      <label>
        Supplemental oxygen
        <select required name="oxygen" defaultValue="">
          <option value="">Select</option>
          <option>No</option>
          <option>Yes</option>
        </select>
      </label>
      <label>
        Consciousness
        <select required name="consciousness" defaultValue="">
          <option value="">Select</option>
          {["A", "C", "V", "P", "U"].map((v) => (
            <option key={v}>{v}</option>
          ))}
        </select>
      </label>
      <label className="wide">
        Notes
        <textarea name="notes" maxLength={3000} />
      </label>
      <Context key={p.id} p={p} />
    </fieldset>
  );
}
export default function Actions({
  p,
  busy,
  setBusy,
  changed,
}: {
  p: Person;
  busy: boolean;
  setBusy: (b: boolean) => void;
  changed: (p?: Person) => void;
}) {
  const [mode, select] = useState("");
  const [message, say] = useState("");
  const [alert, choose] = useState<Row>({});
  const [version, bump] = useState(0);
  const lock = useRef(false);
  const [blocked, block] = useState(false);
  const url = "/api/patients/" + encodeURIComponent(p.id);
  function open(m: string) {
    select(m);
    say("");
  }
  async function save(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    if (lock.current || blocked) return;
    const f = new FormData(e.currentTarget);
    let path = url;
    let body: Row | undefined;
    const obs = mode === "Record observation";
    const ack = mode === "Acknowledge";
    if (mode === "Edit patient") {
      body = {};
      for (const k of fields) {
        const value = String(f.get(k) ?? "").trim();
        if (value !== (p[k] ?? "")) body[k] = value || null;
      }
      if (!Object.keys(body).length) return say("No fields changed.");
    } else if (obs) {
      path += "/observations";
      body = {
        supplemental_oxygen: f.get("oxygen") === "Yes",
        consciousness: f.get("consciousness"),
        eligible_adult_demo: f.has("adult"),
        calculate_ai: false,

        setting: f.get("setting") || null,

        pregnant: flag(f,"pregnant"),

        postpartum: flag(f,"postpartum"),
        calculate_news2: f.has("news"),
        notes: f.get("notes") || null,
      };
      for (const k of Object.keys(vitals)) body[k] = Number(f.get(k));
      if (Number(body.systolic_bp) < Number(body.diastolic_bp))
        return say(
          "Systolic pressure cannot be lower than diastolic pressure.",
        );
      if (f.has("news"))
        body.oxygen_scale = 1;
    } else if (ack) {
      path =
        "/api/alerts/" + encodeURIComponent(String(alert.id)) + "/acknowledge";
      body = { acknowledged_by: String(f.get("by")).trim() };
    } else path += p.is_active ? "/deactivate" : "/reactivate";
    lock.current = true;
    setBusy(true);
    say("");
    try {
      const res = await fetch(path, {
        method: obs ? "POST" : "PATCH",
        headers: body ? { "Content-Type": "application/json" } : {},
        body: JSON.stringify(body),
        redirect: "error",
        signal: AbortSignal.timeout(20000),
      });
      const data = await res.json().catch(() => null);
      if (res.status >= 400 && res.status < 500 && res.status !== 408) {
        const d = data?.detail;
        return say(
          Array.isArray(d)
            ? d.map((x) => x.loc?.slice(1).join(" ") + " " + x.msg).join(" · ")
            : typeof d === "string"
              ? d
              : "Rejected · HTTP " + res.status,
        );
      }
      if (!res.ok) throw Error();
      if (!obs && !ack) {
        const next =
          data?.id === p.id
            ? data
            : await fetch(url, { signal: AbortSignal.timeout(8000) }).then(
                (r) => r.json(),
              );
        if (
          next?.id !== p.id ||
          !next.medical_record_number ||
          typeof next.is_active !== "boolean"
        )
          throw Error();
        changed(next);
      } else changed();
      select(obs ? "observations" : ack ? "alerts" : "");
      bump((v) => v + 1);
      say(
        obs ? outcome(data?.scoring_at_creation) : ack ? "Acknowledged." : "Patient updated.",
      );
    } catch {
      block(true);
      say(
        "Save unconfirmed. Close and reopen the profile to check before retrying.",
      );
    } finally {
      lock.current = false;
      setBusy(false);
    }
  }
  return (
    <div className="patient-tools">
      {!mode || Object.hasOwn(tabs, mode) ? (
        <>

          {p.is_active && (
            <div className="wl-record-section">
              <button
                type="button"
                className="primary wl-record-vitals"
                disabled={busy}
                onClick={() => open("Record observation")}
              >
                + Record vital signs
              </button>

              <p>
                Record vital signs and review assessment
                eligibility before saving.
              </p>
            </div>
          )}

          <div className="wl-section-heading">
            Patient tools
          </div>

          <div className="tool-row wl-patient-actions">
            <WardPanel p={p}/>
            <Maternity key={p.id} p={p}/>


{p.age === 0 && (
  <WardPanel p={p} neonatal/>
)}

            {(p.is_active
              ? ["Edit patient", "Deactivate"]
              : ["Reactivate"]
            ).map((m) => (
              <button key={m} onClick={() => open(m)}>
                {m}
              </button>
            ))}
          </div>

          <div className="wl-section-heading">
            Observation history
          </div>

          <div className="tool-row wl-history-tabs">
            {Object.entries(tabs).map(([k, v]) => (
              <button
                key={k}
                aria-pressed={k === mode}
                onClick={() => open(k === mode ? "" : k)}
              >
                {v}
              </button>
            ))}
          </div>
          {mode && (
            <Records
              key={mode + version}
              tab={mode as Tab}
              url={url}
              id={p.id}
              ack={(r) => {
                choose(r);
                open("Acknowledge");
              }}
            />
          )}
        </>
      ) : (
        <form onSubmit={save}>
          <h2>
            {mode === "Record observation"
              ? "Record vital signs"
              : mode}
          </h2>
          {mode === "Edit patient" ? (
            <Edit p={p} />
          ) : mode === "Record observation" ? (
            <Observe p={p} />
          ) : mode === "Acknowledge" ? (
            <label>
              {String(alert.title)} · Demo reviewer
              <input name="by" required maxLength={100} />
            </label>
          ) : (
            <p>
              {mode} {p.full_name} ({p.medical_record_number})? The record will
              be retained.
            </p>
          )}
          <div className="tool-row">
            <button
              type="button"
              disabled={busy || blocked}
              onClick={() => open("")}
            >
              Cancel
            </button>
            <button className="primary" disabled={busy || blocked}>
              {busy
                ? "Saving…"
                : mode === "Edit patient"
                  ? "Save changes"
                  : mode === "Record observation"
                    ? "Save vital signs"
                    : "Confirm " + mode.toLowerCase()}
            </button>
          </div>
        </form>
      )}
      {message && <p role="status">{message}</p>}
    </div>
  );
}
