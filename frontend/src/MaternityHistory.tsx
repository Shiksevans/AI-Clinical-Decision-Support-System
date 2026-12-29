import MaternityTrends from "./MaternityTrends"
import { useEffect, useState } from "react"

import {
  displayReading,
  displayTime,
  historyUrl,
  verifyHistory,
  type HistoryPage,
  type HistoryTarget,
} from "./maternityHistoryUtils"

type Baby = {
  id: string
  pregnancy_id: string
  identifier_label: string
  fetus_number: number
}

type Props = {
  patientId: string
  episodeId: string
  babies: Baby[]
}

type Selection = {
  label: string
  target: HistoryTarget
}

type Result =
  | { data: HistoryPage; error?: never }
  | { error: string; data?: never }

function HistoryResults({
  selection,
  page,
  start,
  end,
  changePage,
}: {
  selection: Selection
  page: number
  start: string
  end: string
  changePage: (page: number) => void
}) {
  const [result, setResult] = useState<Result>()

  const {
    patientId,
    episodeId,
    subject,
    fetusId,
  } = selection.target

  useEffect(() => {
    const controller = new AbortController()
    let active = true

    async function load() {
      try {
        const target = {
          patientId,
          episodeId,
          subject,
          fetusId,
        }

        const url = historyUrl(target, page, 10, start, end)

        const response = await fetch(url, {
          cache: "no-store",
          signal: controller.signal,
        })

        if (!response.ok) {
          throw Error(
            response.status === 404
              ? "This pregnancy or subject could not be found."
              : "Unable to retrieve observation history."
          )
        }

        const data = verifyHistory(
          await response.json(),
          target,
          page,
          10,
        )

        if (active) setResult({ data })

      } catch (problem) {
        if (active && !controller.signal.aborted) {
          setResult({
            error: problem instanceof Error
              ? problem.message
              : "History could not be loaded.",
          })
        }
      }
    }

    void load()

    return () => {
      active = false
      controller.abort()
    }
  }, [patientId, episodeId, subject, fetusId, page, start, end])

  if (!result) {
    return (
      <p role="status" className="wl-mh-empty">
        Loading observation history...
      </p>
    )
  }

  if (result.error !== undefined) {
    return (
      <div role="alert" className="wl-mh-error">
        {result.error}
      </div>
    )
  }

  const data = result.data

  return (
    <div className="wl-mh-results">

      <div className="wl-mh-summary">
        <strong>{selection.label}</strong>
        <span>
          {data.total} {data.total === 1 ? "record" : "records"}
        </span>
      </div>

      {!data.items.length && (
        <p className="wl-mh-empty">
          No observations found for this subject and date range.
        </p>
      )}

      {data.items.map(panel => (

        <article
          className="wl-mh-panel"
          key={panel.panel_id}
        >

          <div className="wl-mh-panel-head">

            <strong>{displayTime(panel.observed_at)}</strong>

            <small>
              {panel.reading_count}
              {" "}
              {panel.reading_count === 1
                ? "measurement"
                : "measurements"}
            </small>

          </div>

          <div className="wl-mh-grid">

            {panel.readings.map(reading => (

              <div
                key={reading.id}
                className={
                  "wl-mh-value" +
                  (reading.missing_reason !== null
                    ? " missing"
                    : "") +
                  (reading.kind === "text" ? " textual" : "")
                }
              >
                <small>{reading.label}</small>

                <div>

                  <strong>{displayReading(reading)}</strong>

                  {reading.kind === "number" &&
                    reading.number_value !== null &&
                    reading.unit !== "-" &&
                    reading.unit !== "1" && (
                      <span>{reading.unit}</span>
                    )}

                </div>

                {reading.missing_reason !== null && (
                  <p>{reading.missing_reason}</p>
                )}

                {(reading.method ||
                  reading.device ||
                  reading.body_site ||
                  reading.notes) && (
                  <details>
                    <summary>Measurement details</summary>

                    {reading.method && (
                      <p>Method / {reading.method}</p>
                    )}

                    {reading.device && (
                      <p>Device / {reading.device}</p>
                    )}

                    {reading.body_site && (
                      <p>Body site / {reading.body_site}</p>
                    )}

                    {reading.notes && (
                      <p>Notes / {reading.notes}</p>
                    )}
                  </details>
                )}

              </div>

            ))}

          </div>

          <div className="wl-mh-attribution">

            <span>Recorded by {panel.recorded_by}</span>

            <span>{panel.setting}</span>

          </div>

          {panel.notes && (
            <p className="wl-mh-notes">
              {panel.notes}
            </p>
          )}

          <details className="wl-mh-audit">

            <summary>Recording information</summary>

            <p>Saved / {displayTime(panel.created_at)}</p>
            <p>Observation ID / {panel.panel_id}</p>
            <p>Pregnancy ID / {panel.pregnancy_id}</p>

            {panel.fetus_id && (
              <p>Fetal ID / {panel.fetus_id}</p>
            )}

            <p>Simulation only / Yes</p>

            {panel.readings.map(reading => (
              <p key={reading.id}>
                {reading.label}
                {" / Revision "}
                {reading.revision}
              </p>
            ))}

          </details>

        </article>

      ))}

      {data.total_pages > 1 && (
        <div className="wl-mh-pagination">

          <button
            type="button"
            disabled={page <= 1}
            onClick={() => changePage(page - 1)}
          >
            Previous
          </button>

          <span>
            Page {page} of {data.total_pages}
          </span>

          <button
            type="button"
            disabled={!data.has_next}
            onClick={() => changePage(page + 1)}
          >
            Next
          </button>

        </div>
      )}

    </div>
  )
}

export default function MaternityHistory({
  patientId,
  episodeId,
  babies,
}: Props) {
  const [selected, setSelected] = useState<string | null>(null)
  const [start, setStart] = useState("")
  const [end, setEnd] = useState("")
  const [applied, setApplied] = useState({
    start: "",
    end: "",
  })
  const [page, setPage] = useState(1)
  const [refresh, setRefresh] = useState(0)
  const [error, setError] = useState("")

  const subjects: Selection[] = [
    {
      label: "Mother",
      target: {
        patientId,
        episodeId,
        subject: "maternal",
        fetusId: null,
      },
    },
    ...babies
      .filter(b => b.pregnancy_id === episodeId)
      .map(b => ({
        label: b.identifier_label + " / Fetus " + b.fetus_number,
        target: {
          patientId,
          episodeId,
          subject: "fetal" as const,
          fetusId: b.id,
        },
      })),
  ]

  const selection = subjects.find(
    item => (item.target.fetusId ?? "mother") === selected
  )

  function selectSubject(identity: string) {
    setSelected(identity)
    setPage(1)
    setError("")
    setRefresh(value => value + 1)
  }

  function applyDates() {
    if (start && end && start > end) {
      setError("Start date cannot be after end date.")
      return
    }

    setError("")
    setApplied({ start, end })
    setPage(1)
    setRefresh(value => value + 1)
  }

  function resetDates() {
    setStart("")
    setEnd("")
    setApplied({ start: "", end: "" })
    setPage(1)
    setError("")
    setRefresh(value => value + 1)
  }

  return (
    <section className="wl-mh">

      <div className="wl-mh-title">
        <h4>Observation history</h4>
        <small>Newest first / EAT</small>
      </div>

      <p>
        Select the mother or an individual fetus to review
        previously recorded measurements.
      </p>

      <div className="wl-mh-tabs">

        {subjects.map(item => {
          const identity = item.target.fetusId ?? "mother"

          return (
            <button
              key={identity}
              type="button"
              aria-pressed={selected === identity}
              onClick={() => selectSubject(identity)}
            >
              {item.label}
            </button>
          )
        })}

      </div>

      {selection && (
        <>

          <div className="wl-mh-filters">

            <label>
              From
              <input
                type="date"
                value={start}
                onChange={e => setStart(e.target.value)}
              />
            </label>

            <label>
              To
              <input
                type="date"
                value={end}
                onChange={e => setEnd(e.target.value)}
              />
            </label>

          </div>

          <div className="wl-mh-controls">

            <button
              type="button"
              className="primary"
              onClick={applyDates}
            >
              Apply dates
            </button>

            <button type="button" onClick={resetDates}>
              All dates
            </button>

            <button
              type="button"
              onClick={() => setRefresh(value => value + 1)}
            >
              Refresh
            </button>

            <button
              type="button"
              onClick={() => setSelected(null)}
            >
              Hide history
            </button>

          </div>

          {error && (
            <div className="wl-mh-error" role="alert">
              {error}
            </div>
          )}

          <small>
            Showing {applied.start || "earliest record"}
            {" to "}
            {applied.end || "latest record"}
          </small>

          <MaternityTrends
                key={JSON.stringify([
                  patientId,
                  episodeId,
                  selected,
                  refresh,
                ])}
                target={selection.target}
                label={selection.label}
                start={applied.start}
                end={applied.end}
              />

              <HistoryResults
            key={JSON.stringify([
              patientId,
              episodeId,
              selected,
              page,
              applied.start,
              applied.end,
              refresh,
            ])}
            selection={selection}
            page={page}
            start={applied.start}
            end={applied.end}
            changePage={setPage}
          />

        </>
      )}

    </section>
  )
}
