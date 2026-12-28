import Actions from "./ProfileActions";
import { useEffect, useRef, useState } from "react";
import { UserRound, X, ChevronRight } from "lucide-react";
import { patientCollection } from "./patientRoute";

export type Person = {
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
      className="registration profile-sheet"
      aria-label="Patient profile"
      onCancel={(e) => {
        e.preventDefault();
        if (!busy) close();
      }}
    >
      <div className="form-head">
        <h2>
          <UserRound />
          Patient profile
        </h2>
        <button disabled={busy} aria-label="Close profile" onClick={close}>
          <X />
        </button>
      </div>
      <div className="receipt">
        <p>Simulation only · Fictional records</p>
        {status}
        {p && (
          <>
            <h2>{p.full_name}</h2>
            <p>
              {p.medical_record_number} · {p.is_active ? "Active" : "Inactive"}
            </p>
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
                  Age: p.age + " years",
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
