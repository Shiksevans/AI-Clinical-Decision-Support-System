import WardOverview from "./WardOverview"
import DeliveryDashboard from "./DeliveryDashboard"
import LabourMonitor from "./LabourMonitor"
import MaternityHistory from "./MaternityHistory"
import MaternityRecorder from "./MaternityRecorder"
import { readableDate, reviewMaternityDates } from "./maternityDates"

import { useEffect, useRef, useState, type FormEvent } from "react"
import type { Person } from "./PatientProfile"

type Baby = {
  id: string
  pregnancy_id: string
  fetus_number: number
  identifier_label: string
  status: string
  identification_notes: string | null
  identified_on: string | null
}

type Episode = {
  id: string
  patient_id: string
  status: string
  fetal_count: number | null
  registered_fetal_count: number
  identity_status: string
  fetuses: Baby[]
  gravidity: number | null
  parity: number | null
  last_menstrual_period: string | null
  estimated_due_date: string | null
  dating_method: string | null
  dating_reference_date: string | null
  gestational_age_days_at_reference: number | null
  pregnancy_end_date: string | null
  recorded_by: string
  notes: string | null
  care_facility: string | null
  simulation_only: boolean
  created_at: string
}

type Page = {
  patient_id: string
  pregnancies: Episode[]
  page: number
  total: number
  has_next: boolean
}

function localDay() {
  const d = new Date()

  return new Date(
    d.getTime() - d.getTimezoneOffset() * 60000
  ).toISOString().slice(0, 10)
}

function age(e: Episode) {

  const start = e.dating_reference_date
  const days = e.gestational_age_days_at_reference

  const end = e.pregnancy_end_date ??
    (e.status === "active" ? localDay() : null)

  if (!start || days == null || !end) {
    return "Unavailable"
  }

  const n = days + (
    Date.parse(end) - Date.parse(start)
  ) / 86400000

  if (!Number.isInteger(n) || n < 0 || start > end) {
    return "Check dates"
  }

  const weeks = Math.floor(n / 7)
  const remainingDays = n % 7

  return (
    weeks +
    (weeks === 1 ? " week, " : " weeks, ") +
    remainingDays +
    (remainingDays === 1 ? " day on " : " days on ") +
    readableDate(end)
  )
}


function MaternityDateField({
  name,
  max,
  required = false,
}: {
  name: string
  max?: string
  required?: boolean
}) {
  const [selected, setSelected] = useState("")

  return (
    <span className="wl-date-field">
      <input
        type="date"
        name={name}
        max={max}
        required={required}
        value={selected}
        onChange={(event) => setSelected(event.target.value)}
      />

      <span
        className={
          selected
            ? "wl-date-preview wl-date-selected"
            : "wl-date-preview"
        }
        aria-live="polite"
      >
        {selected
          ? readableDate(selected)
          : "Select a date to preview"}
      </span>
    </span>
  )
}

export default function Maternity({ p }: { p: Person }) {

  const dialog = useRef<HTMLDialogElement>(null)

  const base =
    "/api/patients/" +
    encodeURIComponent(p.id) +
    "/pregnancies"

  const [page, setPage] = useState<Page>()

  const [active, setActive] =
    useState<Episode | null>(null)

  const [form, setForm] =
    useState<"new" | Episode | null>(null)

  const [status, setStatus] = useState("active")
  const [count, setCount] = useState(0)
  const [busy, setBusy] = useState(false)
  const [message, setMessage] = useState("")
  const [uncertain, setUncertain] = useState(false)

  const locked = useRef(false)

  function valid(e: Episode) {

    return (
      e.patient_id === p.id &&
      e.simulation_only === true &&
      Array.isArray(e.fetuses) &&
      e.fetuses.every(
        b => b.pregnancy_id === e.id
      )
    )
  }

  async function load(n = 1, notice = "") {

    if (locked.current) return

    locked.current = true

    setBusy(true)
    setMessage(notice)
    setPage(undefined)
    setActive(null)

    try {

      const options = {
        signal: AbortSignal.timeout(15000),
        cache: "no-store" as const,
      }

      const [a, h] = await Promise.all([
        fetch(base + "/active", options),
        fetch(
          base + "?limit=5&page=" + n,
          options
        ),
      ])

      if (!h.ok || (!a.ok && a.status !== 404)) {
        throw Error()
      }

      const data: Page = await h.json()

      const current: Episode | null =
        a.ok ? await a.json() : null

      if (
        data.patient_id !== p.id ||
        data.page !== n ||
        !data.pregnancies.every(valid) ||
        (
          a.ok &&
          (
            !current ||
            !valid(current) ||
            current.status !== "active"
          )
        )
      ) {
        throw Error()
      }

      setPage(data)
      setActive(current)

    } catch {

      setMessage(
        notice +
        " History unavailable. Check FastAPI and refresh."
      )

    } finally {

      locked.current = false
      setBusy(false)
    }
  }

  function begin(target: "new" | Episode) {

    setForm(target)
    setStatus(active ? "completed" : "active")
    setCount(0)
    setMessage("")
    setUncertain(false)
  }

  useEffect(() => {

    if (form !== null) {
      dialog.current?.scrollTo(0, 0)
    }

  }, [form])

  async function save(
    event: FormEvent<HTMLFormElement>
  ) {

    event.preventDefault()

    if (
      !form ||
      locked.current ||
      uncertain ||
      !p.is_active
    ) return

    const f = new FormData(event.currentTarget)

    const value = (k: string) =>
      String(f.get(k) ?? "").trim() || null

    const number = (k: string) =>
      value(k) === null
        ? null
        : Number(value(k))

    const create = form === "new"

    const n =
      create && status !== "active"
        ? 0
        : count

    const expected = create
      ? number("fetal_count")
      : form.fetal_count

    if (
      n &&
      expected != null &&
      n !== expected
    ) {

      setMessage(
        "Identity rows must match the documented fetal count."
      )

      return
    }

    const body: Record<string, unknown> = {

      simulation_only: true,

      recorded_by: value("recorded_by"),

      fetuses: Array.from(
        { length: n },
        (_, i) => ({
          fetus_number: i + 1,
          identifier_label: value("label" + i),
          identified_on: value("date" + i),
          identification_notes: value("note" + i),
        })
      ),
    }

    if (create) {

      body.status = status

      for (const k of [
        "last_menstrual_period",
        "estimated_due_date",
        "dating_method",
        "dating_reference_date",
        "pregnancy_end_date",
        "care_facility",
        "notes",
      ]) {
        body[k] = value(k)
      }

      for (const k of [
        "gravidity",
        "parity",
        "fetal_count",
        "gestational_age_days_at_reference",
      ]) {
        body[k] = number(k)
      }
    }


    const review = reviewMaternityDates(
      {
        lastMenstrualPeriod:
          form === "new"
            ? value("last_menstrual_period")
            : form.last_menstrual_period,

        estimatedDueDate:
          form === "new"
            ? value("estimated_due_date")
            : form.estimated_due_date,

        referenceDate:
          form === "new"
            ? value("dating_reference_date")
            : form.dating_reference_date,

        referenceDays:
          form === "new"
            ? number("gestational_age_days_at_reference")
            : form.gestational_age_days_at_reference,

        endDate:
          form === "new"
            ? value("pregnancy_end_date")
            : form.pregnancy_end_date,

        fetuses: Array.from(
          { length: n },
          (_, i) => ({
            label: value("label" + i) || "Fetus " + (i + 1),
            identifiedOn: value("date" + i),
          })
        ),
      },
      localDay()
    )

    if (review.errors.length > 0) {
      setMessage(
        "Please correct the following dates. " +
        review.errors.join(" ")
      )

      window.alert(
        "Date validation failed\n\n" +
        review.errors.join("\n")
      )

      return
    }

    const reviewText = [
      "WARDLIGHT AI - MATERNITY DATE REVIEW",
      "",
      "Simulation record only.",
      "",
      ...(review.entries.length
        ? review.entries
        : ["No dates recorded."]),
      "",
      ...(review.warnings.length
        ? [
            "CHECK THESE DIFFERENCES",
            ...review.warnings,
            "",
            "Confirm that you have reviewed these differences.",
          ]
        : ["Please check every date before saving."]),
      "",
      "OK = Confirm and save",
      "Cancel = Return to editing",
    ].join("\n")

    if (!window.confirm(reviewText)) {
      setMessage(
        "Save cancelled. Review the entered dates."
      )
      return
    }

    locked.current = true

    setBusy(true)
    setMessage("")

    let saved = false

    try {

      const r = await fetch(
        create
          ? base
          : base + "/" + form.id + "/fetuses",
        {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
          },
          body: JSON.stringify(body),
          signal: AbortSignal.timeout(20000),
          redirect: "error",
        }
      )

      const data = await r.json()

      if ([404, 409, 422].includes(r.status)) {

        setMessage(
          Array.isArray(data.detail)
            ? data.detail.map(
                (d: {
                  loc: string[]
                  msg: string
                }) =>
                  d.loc.slice(1).join(" ") +
                  " " +
                  d.msg
              ).join(" / ")
            : String(data.detail)
        )

        return
      }

      if (
        r.status !== 201 ||
        !valid(data) ||
        (!create && data.id !== form.id)
      ) {
        throw Error()
      }

      saved = true

    } catch {

      setUncertain(true)

      setMessage(
        "Save outcome unknown. Check history before trying again."
      )

    } finally {

      locked.current = false
      setBusy(false)
    }

    if (saved) {

      setForm(null)

      await load(
        1,
        "Saved successfully."
      )

      dialog.current?.scrollTo(0, 0)
    }
  }

  function card(e: Episode) {

    return (
      <article
        key={e.id}
        className="wl-maternity-card"
      >

        <div className="wl-maternity-heading">

          <strong>
            {e.status.toUpperCase()}
          </strong>

          <small>
            Registered{" "}
            {new Date(e.created_at).toLocaleDateString()}
          </small>

        </div>

        <div className="wl-maternity-grid">

          <div>
            <small>Gravidity</small>
            <strong>{e.gravidity ?? "Unknown"}</strong>
          </div>

          <div>
            <small>Parity</small>
            <strong>{e.parity ?? "Unknown"}</strong>
          </div>

          <div>
            <small>Estimated due date</small>
            <strong>
              {readableDate(e.estimated_due_date)}
            </strong>
          </div>

          <div>
            <small>Documented fetal count</small>
            <strong>
              {e.fetal_count ?? "Unknown"}
            </strong>
          </div>

        </div>

        <div className="wl-maternity-age">

          <small>Gestational age from reference</small>

          <strong>{age(e)}</strong>

        </div>

        {p.is_active &&
          e.status === "active" &&
          e.simulation_only &&
          e.patient_id === p.id && (
            <MaternityRecorder
              key={e.id}
              patientId={p.id}
              patientName={p.full_name}
              episodeId={e.id}
              babies={e.fetuses}
            />
          )}

        {e.simulation_only && e.patient_id === p.id && (
          <MaternityHistory
            key={"history-" + e.id}
            patientId={p.id}
            episodeId={e.id}
            babies={e.fetuses}
          />
        )}

        {e.simulation_only && e.patient_id === p.id && (
          <LabourMonitor
            key={"labour-" + e.id}
            patientId={p.id}
            episodeId={e.id}
            babies={e.fetuses}
          />
        )}

        {e.simulation_only && e.patient_id === p.id && (
          <DeliveryDashboard
            key={"delivery-" + e.id}
            patientId={p.id}
            episodeId={e.id}
            babies={e.fetuses}
            count={e.fetal_count}
            writable={p.is_active && e.status === "active"}
          />
        )}

        <h4>Fetal identities</h4>

        <p>
          Registered {e.registered_fetal_count}
          {" / "}
          {e.fetal_count ?? "Unknown"}
          {" / "}
          {e.identity_status}
        </p>

        {e.fetuses.map(b => (

          <div
            key={b.id}
            className="wl-fetus-card"
          >

            <strong>
              {b.identifier_label}
            </strong>

            <p>
              Fetus {b.fetus_number}
              {" / "}
              {b.status}
            </p>

            <p>
              Identified /{" "}
              {readableDate(b.identified_on)}
            </p>

            {b.identification_notes && (
              <p>{b.identification_notes}</p>
            )}

            <details>
              <summary>Fetal identifier</summary>
              <small>{b.id}</small>
            </details>

          </div>

        ))}

        {p.is_active &&
          e.status === "active" &&
          !e.fetuses.length && (

          <button
            type="button"
            className="primary"
            onClick={() => begin(e)}
          >
            Register fetal identities
          </button>

        )}

        <details className="wl-episode-details">

          <summary>Pregnancy episode details</summary>

          <p>
            Last menstrual period /{" "}
            {readableDate(e.last_menstrual_period)}
          </p>

          <p>
            Dating method /{" "}
            {e.dating_method ?? "Unknown"}
          </p>

          <p>
            Reference /{" "}
            {e.gestational_age_days_at_reference ??
              "Unknown"} days on{" "}
            {readableDate(e.dating_reference_date)}
          </p>

          <p>
            Pregnancy end date /{" "}
            {readableDate(e.pregnancy_end_date)}
          </p>

          <p>
            Care facility /{" "}
            {e.care_facility ?? "Not recorded"}
          </p>

          <p>Recorded by / {e.recorded_by}</p>

          {e.notes && <p>{e.notes}</p>}

          <small>Episode ID / {e.id}</small>

        </details>

      </article>
    )
  }

  return (
    <>

      <button
        type="button"
        onClick={() => {

          dialog.current?.showModal()

          if (!form) void load()
        }}
      >
        Maternity
      </button>

      <dialog
        ref={dialog}
        className="registration wl-maternity"
        aria-label="Maternity"
        onCancel={e => {
          if (busy) e.preventDefault()
        }}
      >

        <div className="form-head">

          <h2>Maternity</h2>

          <button
            type="button"
            disabled={busy}
            onClick={() => dialog.current?.close()}
          >
            Close
          </button>

        </div>

        <div className="wl-maternity-body">
          <WardOverview />

          <strong>
            {p.full_name}
            {" / "}
            {p.medical_record_number}
          </strong>

          <p>
            Fictional data only. Calendar dates use
            browser local time. Registration does not
            update scoring eligibility.
          </p>

          {busy && (
            <p role="status">Working...</p>
          )}

          {!form ? (

            <>

              {message && (
                <p role="status">{message}</p>
              )}

              <div className="tool-row">

                {p.is_active && page && (

                  <button
                    className="primary"
                    type="button"
                    onClick={() => begin("new")}
                  >
                    {active
                      ? "Add previous pregnancy"
                      : "+ Register pregnancy"}
                  </button>

                )}

                <button
                  type="button"
                  disabled={busy}
                  onClick={() => load()}
                >
                  Refresh
                </button>

              </div>

              {page && (

                <>

                  <h3>Active pregnancy</h3>

                  {active
                    ? card(active)
                    : (
                      <div className="wl-maternity-card">
                        No active pregnancy recorded.
                      </div>
                    )
                  }

                  <h3>Pregnancy history</h3>

                  <p>
                    {page.total} episodes including active
                    {" / "}Page {page.page}
                  </p>

                  {page.pregnancies
                    .filter(e => e.id !== active?.id)
                    .map(card)}

                  <div className="tool-row">

                    <button
                      type="button"
                      disabled={page.page === 1}
                      onClick={() => load(page.page - 1)}
                    >
                      Previous
                    </button>

                    <button
                      type="button"
                      disabled={!page.has_next}
                      onClick={() => load(page.page + 1)}
                    >
                      Next
                    </button>

                  </div>

                </>

              )}

            </>

          ) : (

            <form
              onSubmit={save}
              style={{ padding: 0 }}
            >

              <fieldset disabled={busy || uncertain}>

                <legend>
                  {form === "new"
                    ? "Pregnancy registration"
                    : "Register fetal identities"}
                </legend>

                <div className="wide wl-date-guidance">
                  <strong>Check dates before saving</strong>
                  <p>
                    Your browser controls the date input format.
                    Use the calendar picker or check the month
                    written beneath every selected date.
                  </p>
                  <p>
                    Example: 7 September 2026
                  </p>
                </div>


                <label>
                  Recorded by *
                  <input
                    name="recorded_by"
                    required
                    maxLength={120}
                  />
                </label>

                {form === "new" && (

                  <>

                    <label>
                      Pregnancy status

                      <select
                        value={status}
                        onChange={e =>
                          setStatus(e.target.value)
                        }
                      >

                        {!active && (
                          <option value="active">
                            Active
                          </option>
                        )}

                        <option value="completed">
                          Completed
                        </option>

                        <option value="closed">
                          Closed
                        </option>

                      </select>

                    </label>

                    <label>
                      Gravidity
                      <input
                        name="gravidity"
                        type="number"
                        min="1"
                      />
                    </label>

                    <label>
                      Parity
                      <input
                        name="parity"
                        type="number"
                        min="0"
                      />
                    </label>

                    <label>
                      Last menstrual period
                      <MaternityDateField name="last_menstrual_period" max={localDay()} />
                    </label>

                    <label>
                      Estimated due date
                      <MaternityDateField name="estimated_due_date" />
                    </label>

                    <label>
                      Dating reference date
                      <MaternityDateField name="dating_reference_date" max={localDay()} />
                    </label>

                    <label>
                      Gestational age at reference (days)
                      <input
                        name="gestational_age_days_at_reference"
                        type="number"
                        min="0"
                      />
                    </label>

                    <label>
                      Dating method
                      <input
                        name="dating_method"
                        maxLength={80}
                      />
                    </label>

                    <label>
                      Documented fetal count
                      <input
                        name="fetal_count"
                        type="number"
                        min="1"
                      />
                    </label>

                    {status !== "active" && (

                      <label>
                        Pregnancy end date
                        <MaternityDateField name="pregnancy_end_date" max={localDay()} required={status === "completed"} />
                      </label>

                    )}

                    <label>
                      Care facility
                      <input
                        name="care_facility"
                        maxLength={160}
                      />
                    </label>

                    <label className="wide">
                      Additional notes
                      <textarea
                        name="notes"
                        maxLength={4000}
                      />
                    </label>

                  </>

                )}

              </fieldset>

              {(form !== "new" ||
                status === "active") && (

                <>

                  <h3>Fetal identity registration</h3>

                  <p>
                    {form === "new"
                      ? "Fetal identities can also be registered later."
                      : "Documented count / " +
                        (form.fetal_count ?? "Unknown")}
                  </p>

                  <p>
                    Submit all known identities together.
                    If the count is blank, the number
                    submitted will be used.
                  </p>

                  {Array.from(
                    { length: count },
                    (_, i) => (

                      <fieldset
                        key={i}
                        disabled={busy || uncertain}
                      >

                        <legend>Fetus {i + 1}</legend>

                        <label>
                          Identification label *

                          <input
                            name={"label" + i}
                            required
                            maxLength={80}
                            placeholder={"Baby " + (i + 1)}
                          />

                        </label>

                        <label>
                          Identified on

                          <MaternityDateField name={"date" + i} max={localDay()} />

                        </label>

                        <label className="wide">
                          Identification notes

                          <textarea
                            name={"note" + i}
                            maxLength={4000}
                          />

                        </label>

                      </fieldset>

                    )
                  )}

                  <div className="tool-row">

                    <button
                      type="button"
                      disabled={busy || uncertain}
                      onClick={() => setCount(count + 1)}
                    >
                      + Add fetus
                    </button>

                    <button
                      type="button"
                      disabled={
                        busy || uncertain || !count
                      }
                      onClick={() => setCount(count - 1)}
                    >
                      Remove last
                    </button>

                  </div>

                </>

              )}

              {message && (

                <p
                  role="alert"
                  className="wl-maternity-message"
                >
                  {message}
                </p>

              )}

              <div className="tool-row">

                <button
                  type="button"
                  disabled={busy}
                  onClick={() => {
                    setForm(null)
                    void load()
                  }}
                >
                  Discard and view history
                </button>

                <button
                  type="submit"
                  className="primary"
                  disabled={
                    busy ||
                    uncertain ||
                    !p.is_active ||
                    (form !== "new" && !count)
                  }
                >
                  {form === "new"
                    ? "Save pregnancy"
                    : "Save identities"}
                </button>

              </div>

            </form>

          )}

        </div>

      </dialog>

    </>
  )
}
