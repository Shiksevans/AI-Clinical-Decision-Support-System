import { useRef, useState, type FormEvent } from "react"

import {
  available,
  eatNow,
  makePanel,
  newDraft,
  type Draft,
  type Subject,
} from "./maternityRecording"

type Baby = {
  id: string
  pregnancy_id: string
  identifier_label: string
  fetus_number: number
  status: string
}

type Props = {
  patientId: string
  patientName: string
  episodeId: string
  babies: Baby[]
}

type Target = {
  subject: Subject
  fetusId: string | null
  label: string
}

type Pending = {
  key: string
  body: string
}

export default function MaternityRecorder({
  patientId,
  patientName,
  episodeId,
  babies,
}: Props) {
  const dialog = useRef<HTMLDialogElement>(null)
  const lock = useRef(false)

  const [target, setTarget] = useState<Target | null>(null)
  const [drafts, setDrafts] = useState<Draft[]>([])
  const [recorder, setRecorder] = useState("")
  const [setting, setSetting] = useState("Maternity")
  const [observed, setObserved] = useState("")
  const [notes, setNotes] = useState("")
  const [search, setSearch] = useState("")
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState("")
  const [success, setSuccess] = useState("")
  const [pending, setPending] = useState<Pending | null>(null)

  const definitions = available(target?.subject ?? "maternal")

  const matches = definitions.filter(item =>
    !drafts.some(d => d.code === item.code) &&
    (
      item.label + " " + item.category + " " + item.code
    ).toLowerCase().includes(search.trim().toLowerCase())
  )

  function begin(next: Target) {
    if (lock.current || pending) return

    setTarget(next)
    setDrafts([])
    setRecorder("")
    setSetting("Maternity")
    setObserved(eatNow())
    setNotes("")
    setSearch("")
    setError("")
    setSuccess("")

    dialog.current?.showModal()
    dialog.current?.scrollTo(0, 0)
  }

  function close() {
    if (lock.current || pending) return
    dialog.current?.close()
    setTarget(null)
  }

  function update(code: string, changes: Partial<Draft>) {
    setDrafts(previous =>
      previous.map(item =>
        item.code === code ? { ...item, ...changes } : item
      )
    )
  }

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()

    if (!target || lock.current) return

    setError("")

    let request = pending

    if (!request) {
      try {
        const panel = makePanel(
          target.subject,
          target.fetusId,
          recorder,
          setting,
          observed,
          notes,
          drafts,
        )

        const review = drafts.map(draft => {
          const item = definitions.find(d => d.code === draft.code)

          return (
            (item?.label ?? draft.code) + ": " +
            (draft.missing
              ? "Missing - " + draft.reason
              : draft.value + " " +
                (item?.unit === "-" ? "" : item?.unit ?? ""))
          )
        })

        const confirmed = window.confirm([
          "CONFIRM SIMULATION OBSERVATION",
          "",
          "Patient: " + patientName,
          "Subject: " + target.label,
          "Time: " + observed.replace("T", " ") + " EAT",
          "Recorder: " + recorder,
          "Setting: " + setting,
          "",
          ...review,
          "",
          "Confirm that the subject and measurements are correct.",
        ].join("\n"))

        if (!confirmed) return

        request = {
          key: crypto.randomUUID(),
          body: JSON.stringify(panel),
        }
      } catch (problem) {
        setError(
          problem instanceof Error
            ? problem.message
            : "Unable to prepare observation."
        )
        return
      }
    }

    lock.current = true
    setBusy(true)
    setPending(request)

    try {
      const response = await fetch(
        "/api/patients/" + encodeURIComponent(patientId) +
        "/pregnancies/" + encodeURIComponent(episodeId) +
        "/observations",
        {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
            "Idempotency-Key": request.key,
          },
          body: request.body,
          signal: AbortSignal.timeout(30000),
        },
      )

      const result = await response.json()

      if ([400, 404, 409, 422].includes(response.status)) {
        const detail = result.detail

        const reason = Array.isArray(detail)
          ? detail.map(
              (d: { msg?: string }) => d.msg ?? "Invalid value"
            ).join(" / ")
          : typeof detail === "string"
            ? detail
            : detail?.message ?? "Observation rejected."

        setError(reason)
        setPending(null)
        return
      }

      if (
        ![200, 201].includes(response.status) ||
        result.patient_id !== patientId ||
        result.pregnancy_id !== episodeId ||
        result.subject_type !== target.subject ||
        result.fetus_id !== target.fetusId ||
        result.panel_id !== request.key ||
        result.simulation_only !== true ||
        result.reading_count !== drafts.length
      ) {
        throw Error("Unexpected recording receipt.")
      }

      setPending(null)

      setSuccess(
        target.label + " - " +
        result.reading_count + " measurement(s) " +
        (response.status === 201
          ? "saved successfully."
          : "already saved. Duplicate prevented.")
      )

      setDrafts([])
      setTarget(null)
      dialog.current?.close()

    } catch {
      setError(
        "Save outcome unknown. Retry the same request below. " +
        "The original request identity and measurements are preserved."
      )
    } finally {
      lock.current = false
      setBusy(false)
    }
  }

  return (
    <section className="wl-observation-tools">

      <h4>Record maternity observations</h4>

      <p>
        Select the mother or a registered fetus.
        Each subject has a separate observation history.
      </p>

      {success && (
        <div className="wl-rec-success" role="status">
          {success}
        </div>
      )}

      <div className="wl-rec-subject">

        <div>
          <strong>Mother</strong>
          <small>21 maternal measurements available</small>
        </div>

        <button
          type="button"
          className="primary"
          disabled={busy || !!pending}
          onClick={() => begin({
            subject: "maternal",
            fetusId: null,
            label: "Mother",
          })}
        >
          + Record maternal observations
        </button>

      </div>

      {babies
        .filter(b =>
          b.status === "active" &&
          b.pregnancy_id === episodeId
        )
        .map(b => (
          <div className="wl-rec-subject fetal" key={b.id}>

            <div>
              <strong>{b.identifier_label}</strong>

              <small>
                Fetus {b.fetus_number} / 29 measurements available
              </small>
            </div>

            <button
              type="button"
              disabled={busy || !!pending}
              onClick={() => begin({
                subject: "fetal",
                fetusId: b.id,
                label: b.identifier_label +
                  " / Fetus " + b.fetus_number,
              })}
            >
              + Record fetal observations
            </button>

          </div>
        ))}

      {!babies.some(b =>
        b.status === "active" &&
        b.pregnancy_id === episodeId
      ) && (
        <p>
          Register an active fetal identity to record fetal measurements.
        </p>
      )}

      <dialog
        ref={dialog}
        className="registration wl-rec-dialog"
        aria-label="Record maternity observations"
        onCancel={event => {
          event.preventDefault()
          close()
        }}
      >
        {target && (
          <form onSubmit={save}>

            <div className="wl-rec-header">

              <div>
                <small>MATERNITY / SIMULATION</small>
                <h2>{target.label}</h2>
                <p>{patientName}</p>
              </div>

              <button
                type="button"
                disabled={busy || !!pending}
                onClick={close}
              >
                Close
              </button>

            </div>

            <div className="wl-rec-body">

              <div className="wl-rec-notice">
                <strong>
                  {target.subject === "maternal"
                    ? "Maternal observation"
                    : "Individual fetal observation"}
                </strong>

                <p>
                  Fictional records only. Verify the selected subject
                  before saving. No automated scoring is performed.
                </p>
              </div>

              <fieldset disabled={busy || !!pending}>

                <legend>Observation details</legend>

                <div className="wl-rec-grid">

                  <label>
                    Recorded by *
                    <input
                      required
                      maxLength={120}
                      value={recorder}
                      onChange={e => setRecorder(e.target.value)}
                    />
                  </label>

                  <label>
                    Care setting *
                    <input
                      required
                      maxLength={100}
                      value={setting}
                      onChange={e => setSetting(e.target.value)}
                    />
                  </label>

                  <label className="wl-rec-wide">
                    Observation date and time (EAT) *
                    <input
                      type="datetime-local"
                      required
                      value={observed}
                      max={eatNow()}
                      onChange={e => setObserved(e.target.value)}
                    />
                    <small>
                      {observed
                        ? observed.replace("T", " ") + " EAT"
                        : "Select observation time"}
                    </small>
                  </label>

                </div>
              </fieldset>

              <fieldset disabled={busy || !!pending}>

                <legend>
                  Add measurements ({definitions.length} available)
                </legend>

                <label>
                  Search measurements
                  <input
                    type="search"
                    placeholder="Search by name or category"
                    value={search}
                    onChange={e => setSearch(e.target.value)}
                  />
                </label>

                <div className="wl-rec-options">

                  {matches.map(item => (
                    <button
                      key={item.code}
                      type="button"
                      onClick={() => {
                        setDrafts(previous =>
                          previous.some(d => d.code === item.code)
                            ? previous
                            : [...previous, newDraft(item.code)]
                        )
                        setSearch("")
                      }}
                    >
                      <span>
                        <strong>{item.label}</strong>
                        <small>
                          {item.category}
                          {item.unit !== "-" ? " / " + item.unit : ""}
                        </small>
                      </span>
                      <b>+</b>
                    </button>
                  ))}

                  {!matches.length && (
                    <p>No additional matching measurements.</p>
                  )}

                </div>
              </fieldset>

              <h3>Selected measurements ({drafts.length})</h3>

              {!drafts.length && (
                <div className="wl-rec-notice">
                  Select one or more measurements above.
                </div>
              )}

              {drafts.map(draft => {
                const item = definitions.find(
                  definition => definition.code === draft.code
                )

                if (!item) return null

                return (
                  <fieldset
                    className="wl-rec-reading"
                    key={draft.code}
                    disabled={busy || !!pending}
                  >
                    <legend>{item.label}</legend>

                    <div className="wl-rec-reading-head">

                      <small>
                        {item.kind === "number"
                          ? "Numeric / " + item.unit
                          : "Text observation"}
                      </small>

                      <button
                        type="button"
                        onClick={() => setDrafts(previous =>
                          previous.filter(d => d.code !== draft.code)
                        )}
                      >
                        Remove
                      </button>

                    </div>

                    <label className="wl-rec-check">
                      <input
                        type="checkbox"
                        checked={draft.missing}
                        onChange={e => update(draft.code, {
                          missing: e.target.checked,
                          value: "",
                          reason: "",
                        })}
                      />
                      Measurement unavailable
                    </label>

                    {draft.missing ? (
                      <label>
                        Reason measurement is missing *
                        <input
                          required
                          maxLength={200}
                          value={draft.reason}
                          onChange={e => update(draft.code, {
                            reason: e.target.value,
                          })}
                        />
                      </label>
                    ) : item.kind === "number" ? (
                      <label>
                        Value ({item.unit}) *
                        <input
                          required
                          type="text"
                          inputMode={item.whole ? "numeric" : "decimal"}
                          value={draft.value}
                          onChange={e => update(draft.code, {
                            value: e.target.value,
                          })}
                        />
                      </label>
                    ) : (
                      <label>
                        Observation *
                        <textarea
                          required
                          rows={3}
                          maxLength={4000}
                          value={draft.value}
                          onChange={e => update(draft.code, {
                            value: e.target.value,
                          })}
                        />
                      </label>
                    )}

                    <details>
                      <summary>Method, device and notes</summary>

                      <div className="wl-rec-grid">

                        <label>
                          Method
                          <input
                            maxLength={120}
                            value={draft.method}
                            onChange={e => update(draft.code, {
                              method: e.target.value,
                            })}
                          />
                        </label>

                        <label>
                          Device
                          <input
                            maxLength={120}
                            value={draft.device}
                            onChange={e => update(draft.code, {
                              device: e.target.value,
                            })}
                          />
                        </label>

                      </div>

                      <label>
                        Measurement notes
                        <textarea
                          rows={2}
                          maxLength={3000}
                          value={draft.notes}
                          onChange={e => update(draft.code, {
                            notes: e.target.value,
                          })}
                        />
                      </label>
                    </details>

                  </fieldset>
                )
              })}

              <label>
                Overall observation notes
                <textarea
                  rows={3}
                  maxLength={3000}
                  value={notes}
                  disabled={busy || !!pending}
                  onChange={e => setNotes(e.target.value)}
                />
              </label>

              {error && (
                <div className="wl-rec-error" role="alert">
                  {error}
                </div>
              )}

              <div className="wl-rec-footer">

                <button
                  type="button"
                  disabled={busy || !!pending}
                  onClick={close}
                >
                  Cancel
                </button>

                <button
                  type="submit"
                  className="primary"
                  disabled={busy || drafts.length === 0}
                >
                  {busy
                    ? "Saving..."
                    : pending
                      ? "Retry same request"
                      : "Review and save measurements"}
                </button>

              </div>

              {pending && !busy && (
                <button
                  type="button"
                  onClick={() => {
                    if (window.confirm(
                      "The previous save may have succeeded. " +
                      "Check the recorded history before re-entering " +
                      "these measurements. Close this form?"
                    )) {
                      setPending(null)
                      dialog.current?.close()
                      setTarget(null)
                    }
                  }}
                >
                  Close and check existing records
                </button>
              )}

            </div>
          </form>
        )}
      </dialog>

    </section>
  )
}
