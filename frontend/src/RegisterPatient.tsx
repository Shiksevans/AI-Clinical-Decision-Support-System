import { patientCollection } from "./patientRoute";
import { useEffect, useRef, useState, type FormEvent } from "react";
import { UserPlus, X, CheckCircle2 } from "lucide-react";

type Saved = { full_name: string; medical_record_number: string; id: string };
function ageOn(birth: string, today: string) {
  if (!birth || birth > today) return "—";
  return (
    Number(today.slice(0, 4)) -
    Number(birth.slice(0, 4)) -
    Number(today.slice(5) < birth.slice(5))
  );
}

export default function RegisterPatient({
  close,
  registered,
}: {
  close: () => void;
  registered: (mrn: string) => void;
}) {
  const dialog = useRef<HTMLDialogElement>(null);
  const lock = useRef(false);
  const [uncertain, setUncertain] = useState(false);
  const [busy, setBusy] = useState(false);
  const [saved, setSaved] = useState<Saved>();
  const [error, setError] = useState("");
  const [dob, setDob] = useState("");
  const now = new Date();
  const today = new Date(now.getTime() - now.getTimezoneOffset() * 60000)
    .toISOString()
    .slice(0, 10);
  useEffect(() => {
    const el = dialog.current!;
    el.showModal();
    return () => el.close();
  }, []);
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (lock.current || saved || uncertain) return;
    const form = new FormData(event.currentTarget);
    const body: Record<string, string | number> = {};
    form.forEach((v, k) => {
      if (String(v).trim()) body[k] = String(v).trim();
    });
    if (!body.first_name || !body.last_name) {
      setError("Enter both names.");
      return;
    }
    if (
      body.weeks !== undefined ||
      body.extra !== undefined
    ) {
      if (
        body.weeks === undefined ||
        body.extra === undefined
      ) {
        setError(
          "Enter both weeks and extra days, including zero."
        );
        return;
      }

      body.gestational_age_days =
        Number(body.weeks) * 7 + Number(body.extra);

      delete body.weeks;
      delete body.extra;
    }

    if (body.utc_offset_minutes !== undefined) {
      body.utc_offset_minutes =
        Number(body.utc_offset_minutes);
    }

    lock.current = true;
    setBusy(true);
    setError("");
    const path = patientCollection;
    let reason = "Connection interrupted or redirect blocked.";
    const ctrl = new AbortController();
    const timeout = setTimeout(() => ctrl.abort(), 20000);
    try {
      const res = await fetch(path, {
        redirect: "error",
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
        signal: ctrl.signal,
      });
      reason = "HTTP " + res.status + " from " + path + ".";
      if (res.status >= 500) throw Error();
      const result = await res.json().catch(() => null);
      if (res.ok && !result) {
        reason += " Missing JSON response.";
        throw Error();
      }
      if (!res.ok) {
        const detail = result?.detail;
        setError(
          Array.isArray(detail)
            ? detail
                .map((d: { loc?: string[]; msg: string }) =>
                  [d.loc?.slice(1).join(" "), d.msg]
                    .filter(Boolean)
                    .join(" — "),
                )
                .join(" · ")
            : typeof detail === "string"
              ? detail
              : reason + " Registration declined.",
        );
        return;
      }
      if (!result.id || !result.medical_record_number) {
        reason += " Missing ID or medical record number.";
        throw Error();
      }
      setSaved(result);
      registered(result.medical_record_number);
    } catch {
      setUncertain(true);
      setError(
        (ctrl.signal.aborted ? "Request timed out." : reason) +
          " Save unconfirmed. Close this form and search the directory before retrying.",
      );
    } finally {
      clearTimeout(timeout);
      lock.current = false;
      setBusy(false);
    }
  }
  return (
    <dialog
      className="registration"
      ref={dialog}
      aria-labelledby="form-title"
      onCancel={(e) => {
        e.preventDefault();
        if (!lock.current) close();
      }}
    >
      <div className="form-head">
        <h2 id="form-title">
          {saved ? <CheckCircle2 /> : <UserPlus />}
          {saved ? "Patient registered" : "Register patient"}
        </h2>
        <button
          type="button"
          disabled={busy}
          aria-label="Close registration"
          onClick={close}
        >
          <X size={20} />
        </button>
      </div>
      {saved ? (
        <div className="receipt">
          <h2>{saved.full_name}</h2>
          <p>Medical record number</p>
          <strong>{saved.medical_record_number}</strong>
          <button className="primary" onClick={close}>
            View in directory
          </button>
        </div>
      ) : (
        <form onSubmit={submit} autoComplete="off">
          <p>Use fictional data only. Fields marked * are required.</p>
          <fieldset disabled={busy}>
            <legend>Patient details</legend>
            <label>
              First name *<input name="first_name" required maxLength={100} />
            </label>
            <label>
              Last name *<input name="last_name" required maxLength={100} />
            </label>
            <label>
              Date of birth *
              <input
                name="date_of_birth"
                type="date"
                required
                max={today}
                value={dob}
                onChange={(e) => setDob(e.target.value)}
              />
            </label>
            <label>
              Age in years<output>{ageOn(dob, today)}</output>
            </label>
            <label>
              Sex *
              <select required name="sex" defaultValue="">
                <option value="" disabled>
                  Select sex
                </option>
                <option>Female</option>
                <option>Male</option>
                <option>Other</option>
                <option>Unknown</option>
              </select>
            </label>
            <label>
              Phone number
              <input
                type="tel"
                name="phone_number"
                placeholder="+254…"
                maxLength={16}
                pattern="[+]?[0-9]{7,15}"
                title="Enter 7 to 15 digits with an optional leading +"
              />
            </label>
          </fieldset>
          <fieldset disabled={busy}>
            <legend>Clinical details</legend>

            {dob && (
              <details key={dob} className="wide">
                <summary>Optional birth details</summary>

                <p>
                  Leave unknown fields blank.
                  Changing birth date clears these fields.
                </p>

                <label>
                  Local time at birth
                  <input
                    name="local_birth_time"
                    type="time"
                  />
                </label>

                <label>
                  UTC offset at birth

                  <select
                    name="utc_offset_minutes"
                    defaultValue=""
                  >
                    <option value="">Unknown</option>

                    {Array.from(
                      { length: 113 },
                      (_, i) => (i - 56) * 15
                    ).map((m) => (
                      <option key={m} value={m}>
                        UTC{m < 0 ? "-" : "+"}
                        {String(
                          Math.floor(Math.abs(m) / 60)
                        ).padStart(2, "0")}
                        :
                        {String(
                          Math.abs(m) % 60
                        ).padStart(2, "0")}
                      </option>
                    ))}
                  </select>
                </label>

                <label>
                  Gestational weeks at birth

                  <input
                    type="number"
                    min={20}
                    max={44}
                    name="weeks"
                  />
                </label>

                <label>
                  Additional days (0 to 6)

                  <input
                    type="number"
                    min={0}
                    max={6}
                    name="extra"
                  />
                </label>
              </details>
            )}
            <label>
              Blood group
              <select name="blood_group" defaultValue="">
                <option value="">Unknown</option>
                {["A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-"].map((g) => (
                  <option key={g}>{g}</option>
                ))}
              </select>
            </label>
            <label>
              Allergies
              <input name="allergies" maxLength={2000} />
            </label>
            <label className="wide">
              Medical history
              <textarea name="medical_history" maxLength={5000} rows={3} />
            </label>
          </fieldset>
          {error && <p role="alert">{error}</p>}
          <div className="actions">
            <button type="button" disabled={busy} onClick={close}>
              Cancel
            </button>
            <button className="primary" disabled={busy || uncertain}>
              {busy ? "Saving…" : "Save patient"}
            </button>
          </div>
        </form>
      )}
    </dialog>
  );
}
