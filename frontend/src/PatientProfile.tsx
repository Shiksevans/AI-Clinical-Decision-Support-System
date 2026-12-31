import ChartWorkspace from "./ChartWorkspace"
import Doctor from "./Doctor"
import Actions from "./ProfileActions";
import { useEffect, useRef, useState } from "react";
import { UserRound, X, ChevronRight } from "lucide-react";
import { patientCollection } from "./patientRoute";

type Span = {
  weeks: number;
  days: number;
};

type BirthInfo = {
  chronological?: {
    minutes: number | null;
    hours: number | null;
    days: number | null;
    calendar_days: number;
    calendar_months: number;
  };

  gestation?: Span | null;
  corrected?: Span | null;
  postmenstrual?: Span | null;

  days_to_term?: number | null;
  estimated_due_date?: string | null;
  status: string;
  as_of: string;
};


function profileAge(p: Person) {

  const a = p.age_details?.chronological;

  if (!a || a.calendar_months >= 24) {
    return p.age === 0
      ? "Under 1 year"
      : p.age + " years";
  }

  if (a.calendar_months >= 1) {
    return a.calendar_months + " completed months";
  }

  if (a.minutes == null) {
    return a.calendar_days + " calendar days (date only)";
  }

  if (a.minutes < 60) {
    return a.minutes + " completed minutes";
  }

  if (a.hours != null && a.hours < 48) {
    return a.hours + " completed hours";
  }

  return a.days + " completed days";
}

function BirthSummary({
  info,
}: {
  info?: BirthInfo | null;
}) {

  if (!info) return null;

  const a = info.chronological;

  if (!a) {
    return (
      <p>
        Review birth details before calculating age.
      </p>
    );
  }

  const span = (v: Span) =>
    v.weeks + " weeks, " + v.days + " days";

  return (
    <div>
      <p>
        Age snapshot /{" "}
        {new Date(info.as_of).toLocaleString()}
      </p>

      {a.calendar_months < 24 && (
        <p>
          {a.minutes === null
            ? a.calendar_days + " calendar days (date only)"
            : a.minutes < 60
            ? a.minutes + " completed minutes"
            : Number(a.hours) < 48
            ? a.hours + " completed hours"
            : a.days + " completed days"}
        </p>
      )}

      {info.gestation && (
        <p>
          Gestational age at birth /{" "}
          {span(info.gestation)}
        </p>
      )}

      {info.estimated_due_date && (
        <p>
          Derived due date /{" "}
          {info.estimated_due_date}
        </p>
      )}

      {info.postmenstrual && (
        <p>
          Postmenstrual age /{" "}
          {span(info.postmenstrual)}
        </p>
      )}

      {info.corrected && (
        <p>
          Corrected age /{" "}
          {span(info.corrected)}
        </p>
      )}

      {info.days_to_term != null && (
        <p>
          Days to 40-week reference /{" "}
          {info.days_to_term}
        </p>
      )}

      {info.status === "birth_time_or_offset_missing" && (
        <p>Exact elapsed time unavailable.</p>
      )}
    </div>
  );
}

export type Person = {
  age_details?: BirthInfo | null;
  first_name: string;
  last_name: string;
  id: string;
  full_name: string;
  medical_record_number: string;
  date_of_birth: string;
  age: number;
  sex: string;
  phone_number: string | null;
  blood_group: string | null;
  allergies: string | null;
  medical_history: string | null;
  is_active: boolean;
  created_at: string;
  updated_at: string;
};
type Assessment = {
  id: string;
  created_at: string;
  flagged: boolean;
  threshold: number;
  anomaly_score: number;
  model_version: string;
};
function useData<T>(url: string, validate: (value: T) => boolean) {
  const [value, setValue] = useState<T>();
  const [error, setError] = useState("");
  const [attempt, retry] = useState(0);
  const check = useRef(validate);
  useEffect(() => {
    const ctrl = new AbortController();
    const timeout = setTimeout(() => ctrl.abort(), 15000);
    let active = true;
    fetch(url, { signal: ctrl.signal, cache: "no-store" })
      .then(async (res) => {
        if (!res.ok) throw Error("HTTP " + res.status);
        const result = await res.json();
        if (!check.current(result)) throw Error("Unexpected response");
        if (active) setValue(result);
      })
      .catch((err) => {
        if (active)
          setError(ctrl.signal.aborted ? "Request timed out" : err.message);
      })
      .finally(() => clearTimeout(timeout));
    return () => {
      active = false;
      ctrl.abort();
      clearTimeout(timeout);
    };
  }, [url, attempt]);
  return {
    value,
    status: error ? (
      <div role="alert">
        {error}
        <button
          onClick={() => {
            setError("");
            retry((n) => n + 1);
          }}
        >
          Retry
        </button>
      </div>
    ) : !value ? (
      <p role="status">Loading…</p>
    ) : null,
  };
}
function History({
  id,
  page,
  move,
}: {
  id: string;
  page: number;
  move: (p: number) => void;
}) {
  const { value, status } = useData<Assessment[]>(
    "/api/ai/patients/" +
      encodeURIComponent(id) +
      "/assessments?limit=6&offset=" +
      page * 5,
    (rows) =>
      Array.isArray(rows) &&
      rows.every(
        (r) =>
          r &&
          typeof r.flagged === "boolean" &&
          Number.isFinite(r.anomaly_score) &&
          Number.isFinite(r.threshold),
      ),
  );
  return (
    <>
      {status}
      {value?.length === 0 && <p>No saved AI assessments on this page.</p>}
      {value?.slice(0, 5).map((row) => (
        <div className="assessment-row" key={row.id}>
          <div>
            <strong>{row.flagged ? "Flagged" : "Unflagged"}</strong>
            <p>
              {new Date(row.created_at).toLocaleString()} · Model{" "}
              {row.model_version}
            </p>
          </div>
          <div>
            Score {row.anomaly_score.toFixed(4)}
            <p>Threshold {row.threshold.toFixed(4)}</p>
          </div>
        </div>
      ))}
      {(page > 0 || !!(value && value.length > 5)) && (
        <div className="flex gap-4 mt-4">
          <button disabled={!page} onClick={() => move(page - 1)}>
            Newer
          </button>
          <button
            disabled={!value || value.length <= 5}
            onClick={() => move(page + 1)}
          >
            Older
          </button>
        </div>
      )}
    </>
  );
}
function Profile({ id, close }: { id: string; close: () => void }) {
  const [busy, setBusy] = useState(false);
  const [version, update] = useState(0);
  const [person, change] = useState<Person>();
  const dialog = useRef<HTMLDialogElement>(null);
  const [compact35,size35]=useState(false)
  const dirty35=useRef(false)
  useEffect(()=>{
    function warn(e:BeforeUnloadEvent){if(dirty35.current){e.preventDefault();e.returnValue=""}}
    window.addEventListener("beforeunload",warn)
    return ()=>window.removeEventListener("beforeunload",warn)
  },[])
  function exit35(){
    if(!busy&&(!dirty35.current||window.confirm("Close patient chart? Any unsaved entries will be lost.")))close()
  }
  const [page, move] = useState(0);
  const { value: original, status } = useData<Person>(
    patientCollection + encodeURIComponent(id),
    (v) =>
      v?.id === id &&
      typeof v.is_active === "boolean" &&
      !!v.medical_record_number,
  );
  useEffect(() => {
    const el = dialog.current!;
    el.showModal();
    return () => el.close();
  }, []);
  const p = person ?? original;
  return (
    <dialog
      ref={dialog}
      className={"registration profile-sheet chartSheet35"+(compact35?" compact35":"")}
      aria-label="Patient profile" onChangeCapture={()=>{dirty35.current=true}}
      onCancel={(e) => {
        e.preventDefault();
        exit35();
      }}
    >
      <div className="form-head">
        <h2>
          <UserRound />
          Patient profile
        </h2>
        <button type="button" className="size35" onClick={()=>size35(v=>!v)}>{compact35?"Full screen":"Compact"}</button>
        <button disabled={busy} aria-label="Close profile" onClick={exit35}>
          <X />
        </button>
      </div>
      <div className="receipt">
        <p>Simulation only · Fictional records</p>
        {status}
        {p && (
          <>
            <ChartWorkspace key={p.id} p={p} busy={busy} doctor={<Doctor embedded35 key={p.id} id={p.id} name={p.full_name} allergies={p.allergies} history={p.medical_history}/>}>
            <h2>{p.full_name}</h2>
            <p>
              {p.medical_record_number} · {p.is_active ? "Active" : "Inactive"}
            </p>
            <BirthSummary info={p.age_details} />
            <Actions
              p={p}
              busy={busy}
              setBusy={setBusy}
              changed={(v) => {
                if (v) change(v);
                move(0);
                update((n) => n + 1);
              }}
            />
            <details open>
              <summary>Patient details</summary>
              <dl>
                {Object.entries({
                  "Date of birth": p.date_of_birth,
                  Age: profileAge(p),
                  Sex: p.sex,
                  "Blood group": p.blood_group,
                  Phone: p.phone_number,
                  Registered: new Date(p.created_at).toLocaleDateString(),
                  Allergies: p.allergies,
                  "Medical history": p.medical_history,
                  "Patient ID": p.id,
                }).map(([key, val]) => (
                  <div key={key}>
                    <dt>{key}</dt>
                    <dd>{val || "Not recorded"}</dd>
                  </div>
                ))}
              </dl>
            </details>
            <h2>AI assessment history</h2>
            <p>Synthetic anomaly scores · Newest first</p>
            <History
              key={version + "-" + page}
              id={id}
              page={page}
              move={move}
            />
          </ChartWorkspace>
          </>
        )}
      </div>
    </dialog>
  );
}
export default function PatientProfile({
  id,
  name,
  reload,
}: {
  reload: () => void;
  id: string;
  name: string;
}) {
  const [open, setOpen] = useState(false);
  return (
    <>
      <button className="profile-link" onClick={() => setOpen(true)}>
        <ChevronRight size={16} />
        {name}
      </button>
      {open && (
        <Profile
          id={id}
          close={() => {
            setOpen(false);
            reload();
          }}
        />
      )}
    </>
  );
}
