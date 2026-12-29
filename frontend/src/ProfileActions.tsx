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
function Observe({ p }: { p: Person }) {
  const [adult, enable] = useState(false);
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
      {p.age >= 18 && (
        <label className="wide">
          <input
            type="checkbox"
            name="adult"
            checked={adult}
            onChange={(e) => enable(e.target.checked)}
          />
          Eligible synthetic adult demo · enable rule evaluation
        </label>
      )}
      {adult && (
        <>
          <label>
            <input type="checkbox" name="ai" />
            Calculate AI
          </label>
          <label>
            <input type="checkbox" name="news" />
            Calculate NEWS2 · confirmed non-pregnant simulation, Scale 1
          </label>
        </>
      )}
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
        calculate_ai: f.has("ai"),
        calculate_news2: f.has("news"),
        notes: f.get("notes") || null,
      };
      for (const k of Object.keys(vitals)) body[k] = Number(f.get(k));
      if (Number(body.systolic_bp) < Number(body.diastolic_bp))
        return say(
          "Systolic pressure cannot be lower than diastolic pressure.",
        );
      if (f.has("news"))
        Object.assign(body, { pregnant: false, oxygen_scale: 1 });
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
        obs ? "Observation saved." : ack ? "Acknowledged." : "Patient updated.",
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
