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
      <p>Recent records · First page</p>
      {rows.map((r, i) => {
        const score = r.total_score ?? r.news2_score ?? r.score;
        const time = r.recorded_at ?? r.assessed_at ?? r.created_at;
        return (
          <article key={i}>
            <p>
              {time
                ? new Date(String(time)).toLocaleString()
                : "Time unavailable"}
            </p>
            {tab === "observations" ? (
              <>
                {Object.entries(vitals).map(([k, label]) => (
                  <span key={k}>
                    {label} <b>{String(r[k] ?? "—")}</b>{" "}
                  </span>
                ))}
                <p>
                  Supplemental oxygen {String(r.supplemental_oxygen ?? "—")} ·
                  Consciousness {String(r.consciousness ?? "—")}
                </p>
                <p>{String(r.notes ?? "")}</p>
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
          <div className="tool-row">
<WardPanel p={p}/>

{p.age === 0 && (
  <WardPanel p={p} neonatal/>
)}

            {(p.is_active
              ? ["Edit patient", "Record observation", "Deactivate"]
              : ["Reactivate"]
            ).map((m) => (
              <button key={m} onClick={() => open(m)}>
                {m}
              </button>
            ))}
          </div>
          <div className="tool-row">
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
          <h2>{mode}</h2>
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
                  : "Confirm " + mode.toLowerCase()}
            </button>
          </div>
        </form>
      )}
      {message && <p role="status">{message}</p>}
    </div>
  );
}
