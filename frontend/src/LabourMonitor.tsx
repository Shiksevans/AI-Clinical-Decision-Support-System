import { useEffect, useState } from "react"

import {
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts"

import {
  displayTime,
  historyUrl,
  verifyHistory,
  type HistoricalPanel,
  type HistoryTarget,
} from "./maternityHistoryUtils"

import {
  labourDefinitions,
  labourEntries,
  labourSeries,
  labourScale,
  compareLabour,
  demoLabour,
  latestLabourEntry,
  validLabourWindow,
  type LabourEntry,
  type LabourDefinition,
} from "./labourMonitorUtils"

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

type ViewProps = {
  patientId: string
  episodeId: string
  fetusId: string | null
  fetalLabel: string
  start: string
  end: string
}

function todayEAT() {
  return new Date(Date.now() + 10800000)
    .toISOString()
    .slice(0, 10)
}

function axisTime(value: number) {
  return new Intl.DateTimeFormat("en-GB", {
    timeZone: "Africa/Nairobi",
    day: "2-digit",
    month: "short",
    hour: "2-digit",
    minute: "2-digit",
    hourCycle: "h23",
  }).format(new Date(value))
}

async function fetchPanels(
  target: HistoryTarget,
  start: string,
  end: string,
  signal: AbortSignal,
) {
  const result: HistoricalPanel[] = []
  const ids = new Set<string>()
  let total: number | undefined

  for (let page = 1; ; page++) {
    const url = historyUrl(target, page, 100, start, end)

    const response = await fetch(url, {
      signal,
      cache: "no-store",
    })

    if (!response.ok) {
      throw Error("Unable to retrieve labour observations.")
    }

    const data = verifyHistory(
      await response.json(),
      target,
      page,
      100,
    )

    if (total === undefined) total = data.total

    if (total !== data.total) {
      throw Error("Observation history changed. Refresh the view.")
    }

    if (total > 5000) {
      throw Error("Select a shorter observation period.")
    }

    for (const item of data.items) {
      if (ids.has(item.panel_id)) {
        throw Error("Duplicate observation panel.")
      }

      ids.add(item.panel_id)
      result.push(item)
    }

    if (!data.has_next) break
  }

  if (result.length !== total) {
    throw Error("Incomplete labour history.")
  }

  return result
}

function LabourChart({
  definition,
  entries,
  domain,
}: {
  definition: LabourDefinition
  entries: LabourEntry[]
  domain: [number, number]
}) {
  const points = labourSeries(entries, definition.code)

  const recorded = points.filter(point => point.value !== null)

  const scale = labourScale(definition.code,
    points.flatMap(p => p.value === null ? [] : [p.value]))
  const gaps = points.length - recorded.length
  const latestPoint = points[points.length - 1]

  const comparison = compareLabour(
    entries,
    definition.code
  )

  const chartTicks = scale.outside
    ? undefined
    : definition.code === "cervical_dilation"
      ? [0, 2, 4, 6, 8, 10]
      : definition.code === "cervical_effacement"
        ? [0, 25, 50, 75, 100]
        : undefined

  const colour = definition.subject === "fetal"
    ? "#b69aff"
    : definition.code === "cervical_dilation"
      ? "#49ddc7"
      : "#78b8ff"

  return (
    <article className="wl-labour-chart" style={{minWidth: 0, margin: 0}}>

      <div className="wl-labour-heading">

        <strong>{definition.label}</strong>

        <small>
          {definition.unit}
          {" / "}
          {recorded.length} recorded
        </small>

      </div>

      {latestPoint && (
        <div
          className="wl-labour-current-reading"
          data-subject={definition.subject}
        >

          <div>
            <small>Latest observation in selected period</small>

            <strong>
              {latestPoint.value === null
                ? "Not recorded"
                : String(latestPoint.value)}

              {latestPoint.value !== null && (
                <span>{" "}{definition.unit}</span>
              )}
            </strong>
          </div>

          <time dateTime={new Date(latestPoint.time).toISOString()}>
            {displayTime(
              new Date(latestPoint.time).toISOString()
            )}
          </time>

          {latestPoint.value === null && latestPoint.missing && (
            <small className="wl-labour-missing-reason">
              {latestPoint.missing}
            </small>
          )}

        </div>
      )}

      {comparison && (
        <div className="wl-labour-comparison">

          <div>
            <small>Previous observation</small>

            <strong>
              {String(comparison.previous.value)}
              {" "}
              {definition.unit}
            </strong>

            <small>
              {displayTime(
                new Date(
                  comparison.previous.time
                ).toISOString()
              )}
            </small>
          </div>

          <div>
            <small>Change</small>

            <strong>
              {typeof comparison.change === "number"
                ? comparison.change === 0
                  ? "Unchanged"
                  : (
                    (comparison.change > 0
                      ? "Increase +"
                      : "Decrease ")
                    + String(comparison.change)
                    + " "
                    + (definition.unit === "%"
                      ? "pp"
                      : definition.unit)
                  )
                : comparison.change}
            </strong>
          </div>

        </div>
      )}

      {scale.outside && <p role="alert">Outside display range. Axis rescaled.</p>}
      {gaps > 0 && <small>Explicitly missing readings: {gaps}</small>}
      {!recorded.length ? (
        <p className="wl-labour-empty">
          No numeric measurements recorded in this period.
        </p>
      ) : (
        <>

          <div className="wl-labour-plot">

            <ResponsiveContainer width="100%" height={165}>

              <LineChart
                data={points}
                margin={{ top: 15, right: 22, bottom: 6, left: 0 }}
              >

                <CartesianGrid
                  stroke="#30455e"
                  strokeDasharray="4 5"
                />

                <XAxis
                  dataKey="time"
                  type="number"
                  scale="time"
                  domain={domain}
                  tickFormatter={axisTime}
                  tick={{ fill: "#acc4dd", fontSize: 10 }}
                  minTickGap={35}
                  height={40}
                />

                <YAxis
                  width={52}
                  domain={scale.domain}
                  ticks={chartTicks}
                  interval={chartTicks ? 0 : "preserveEnd"}
                  allowDecimals={definition.code !== "contractions_per_ten_minutes"}
                  tick={{ fill: "#acc4dd", fontSize: 11 }}
                />

                <Tooltip
                  labelFormatter={value =>
                    displayTime(new Date(Number(value)).toISOString())
                  }
                  formatter={value => [
                    value == null
                      ? "Not recorded"
                      : String(value) + " " + definition.unit,
                    definition.label,
                  ]}
                  filterNull={false}
                  contentStyle={{
                    background: "#102136",
                    border: "1px solid #41607d",
                    borderRadius: "10px",
                    color: "#eef6ff",
                    fontSize: "12px",
                  }}
                />

                <Line
                  type="linear"
                  dataKey="value"
                  stroke={colour}
                  strokeWidth={3}
                  connectNulls={false}
                  dot={{ r: 4, fill: colour }}
                  activeDot={{ r: 7 }}
                  isAnimationActive={false}
                />

              </LineChart>

            </ResponsiveContainer>

          </div>

          {recorded.length === 1 && (
            <small>
              One recorded point. Additional measurements
              are needed to show progression.
            </small>
          )}

        </>
      )}

    </article>
  )
}

function LabourResults({
  patientId,
  episodeId,
  fetusId,
  fetalLabel,
  start,
  end,
}: ViewProps) {
  const [entries, setEntries] = useState<LabourEntry[]>()
  const [error, setError] = useState("")

  useEffect(() => {
    let active = true
    const controller = new AbortController()

    async function load() {
      try {
        const mother: HistoryTarget = {
          patientId,
          episodeId,
          subject: "maternal",
          fetusId: null,
        }

        const fetal: HistoryTarget = {
          patientId,
          episodeId,
          subject: "fetal",
          fetusId,
        }

        const [maternalPanels, fetalPanels] = await Promise.all([
          fetchPanels(mother, start, end, controller.signal),
          fetusId
            ? fetchPanels(fetal, start, end, controller.signal)
            : Promise.resolve([]),
        ])

        const result = labourEntries(
          [...maternalPanels, ...fetalPanels],
          fetusId,
          fetalLabel,
        )

        if (active) setEntries(result)

      } catch (problem) {
        if (active && !controller.signal.aborted) {
          setError(
            problem instanceof Error
              ? problem.message
              : "Labour history unavailable."
          )
        }
      }
    }

    void load()

    return () => {
      active = false
      controller.abort()
    }
  }, [
    patientId,
    episodeId,
    fetusId,
    fetalLabel,
    start,
    end,
  ])

  if (error) {
    return <div className="wl-mh-error" role="alert">{error}</div>
  }

  if (!entries) {
    return <p role="status">Loading labour observations...</p>
  }

  const domain: [number, number] = [
    Date.parse(start + "T00:00:00+03:00"),
    Date.parse(end + "T23:59:59.999+03:00"),
  ]

  return (
    <LabourDisplay
      entries={entries}
      domain={domain}
      fetalLabel={fetalLabel}
      includeFetal={fetusId !== null}
      demo={false}
    />
  )
}

function printLabourReport(
  entries: LabourEntry[],
  label: string,
  domain: [number, number],
  demo: boolean,
) {
  const report = window.open("", "_blank")

  if (!report) {
    window.alert("Allow pop-ups to open the print report.")
    return
  }

  const doc = report.document

  doc.title = "WardLight - Simulation report"

  const style = doc.createElement("style")

  style.textContent = `
    body {
      font-family: Arial, sans-serif;
      color: #14283c;
      margin: 32px;
      font-size: 12px;
    }

    h1 {
      font-size: 22px;
    }

    h2 {
      font-size: 16px;
    }

    table {
      width: 100%;
      border-collapse: collapse;
    }

    th, td {
      border: 1px solid #b7c4d0;
      text-align: left;
      padding: 8px;
      overflow-wrap: anywhere;
    }

    th {
      background: #e8eff5;
    }

    tr {
      break-inside: avoid;
    }

    .notice {
      font-weight: bold;
      padding: 12px;
      border: 2px solid #8c5c13;
    }

    @media print {
      button { display: none; }
      thead { display: table-header-group; }
    }
  `

  doc.head.appendChild(style)

  function add(tag: string, content: string) {
    const element = doc.createElement(tag)
    element.textContent = content
    doc.body.appendChild(element)
    return element
  }

  add("h1", "WardLight AI - Labour observation report")

  const notice = add(
    "p",
    demo
      ? "SYNTHETIC DEMONSTRATION - NOT A PATIENT RECORD"
      : "SIMULATION ONLY - NOT FOR CLINICAL DECISIONS"
  )

  notice.className = "notice"

  add("h2", label)

  add(
    "p",
    displayTime(new Date(domain[0]).toISOString())
      + " to "
      + displayTime(new Date(domain[1]).toISOString())
      + " / EAT"
  )

  add(
    "p",
    "Observation readings: " + entries.length
  )

  const table = doc.createElement("table")
  const head = table.createTHead()
  const header = head.insertRow()

  for (const heading of [
    "Time (EAT)",
    "Subject",
    "Measurement",
    "Value",
    "Unit",
  ]) {
    const cell = doc.createElement("th")
    cell.textContent = heading
    header.appendChild(cell)
  }

  const body = table.createTBody()

  for (const entry of entries) {
    const row = body.insertRow()

    const values = [
      displayTime(new Date(entry.time).toISOString()),
      entry.subject,
      entry.definition.label,
      entry.value === null
        ? "Not recorded: " + (entry.missing ?? "")
        : String(entry.value),
      entry.definition.unit,
    ]

    for (const value of values) {
      row.insertCell().textContent = value
    }
  }

  doc.body.appendChild(table)

  const print = add("button", "Print report")

  print.addEventListener("click", () => report.print())

  report.focus()
}

function LabourDisplay({
  entries,
  domain,
  fetalLabel,
  includeFetal,
  demo,
}: {
  entries: LabourEntry[]
  domain: [number, number]
  fetalLabel: string
  includeFetal: boolean
  demo: boolean
}) {
  const [hideEmpty, setHideEmpty] = useState(false)

  const definitions = labourDefinitions.filter(
    item => item.subject === "maternal" || includeFetal
  )

  return (
    <div className="wl-labour-results">

      <div className="wl-labour-heading">
        <strong>
          Mother{includeFetal ? " + " + fetalLabel : ""}
        </strong>
        <small>{entries.length} measurements</small>
      </div>

      <div className="wl-labour-display-tools">

        <button
          type="button"
          aria-pressed={hideEmpty}
          onClick={() => setHideEmpty(value => !value)}
        >
          {hideEmpty
            ? "Show empty charts"
            : "Hide empty charts"}
        </button>

        <button
          type="button"
          onClick={() => printLabourReport(
            entries,
            includeFetal
              ? "Mother + " + fetalLabel
              : "Mother only",
            domain,
            demo,
          )}
        >
          Print observations
        </button>

      </div>

      <h4>Latest observations in selected period</h4>

      <div className="wl-labour-grid">

        {definitions.map(definition => {
          const latest = latestLabourEntry(
            entries, definition.code
          )

          return (
            <div key={definition.code}>

              <small>{definition.label}</small>

              <strong>
                {!latest
                  ? "No record"
                  : latest.value === null
                    ? "Not recorded"
                    : String(latest.value)}
              </strong>

              {latest && latest.value !== null && (
                <small>{definition.unit}</small>
              )}

              {latest && (
                <small>
                  {displayTime(new Date(latest.time).toISOString())}
                </small>
              )}

              {latest?.missing && <p>{latest.missing}</p>}

            </div>
          )
        })}

      </div>

      <h4>Digital partograph</h4>

      <p>
        Charts share the selected time window.
        Gaps represent explicitly missing measurements.
      </p>

      {(["maternal", "fetal"] as const).map(subject => {
        const items = definitions.filter(d => d.subject === subject)

        if (!items.length) return null

        return (
          <section
            key={subject}
            aria-label={subject + " measurements"}
          >

            <h5>
              {subject === "maternal" ? "Mother" : fetalLabel}
            </h5>

            <div style={{
              display: "grid",
              gap: 12,
              gridTemplateColumns:
                "repeat(auto-fit, minmax(min(100%, 270px), 1fr))",
            }}>

              {items.filter(d =>
                d.numeric && (
                  !hideEmpty ||
                  entries.some(e =>
                    e.definition.code === d.code
                  )
                )
              ).map(d => (
                <LabourChart
                  key={d.code}
                  definition={d}
                  entries={entries}
                  domain={domain}
                />
              ))}

            </div>

            {items.filter(d => !d.numeric).map(d => {
              const rows = entries.filter(
                e => e.definition.code === d.code
              )

              return (
                <details key={d.code}>

                  <summary>
                    {d.label} ({rows.length})
                  </summary>

                  {!rows.length && (
                    <p>No record in this period.</p>
                  )}

                  <ol>
                    {rows.map(row => (
                      <li key={row.id}>

                        {displayTime(
                          new Date(row.time).toISOString()
                        )}

                        {" / "}

                        {row.value ?? (
                          "Not recorded: " + row.missing
                        )}

                      </li>
                    ))}
                  </ol>

                </details>
              )
            })}

          </section>
        )
      })}

      <details className="wl-labour-timeline">

        <summary>
          Labour observation timeline ({entries.length})
        </summary>

        {!entries.length && (
          <p>No observations in the selected period.</p>
        )}

        {[...entries].reverse().map(entry => (

          <article key={entry.id}>

            <small>
              {displayTime(new Date(entry.time).toISOString())}
            </small>

            <strong>
              {entry.subject} / {entry.definition.label}
            </strong>

            <p>
              {entry.value === null
                ? "Not recorded: " + entry.missing
                : String(entry.value) + " " + entry.definition.unit}
            </p>

            <small>
              {entry.recordedBy} / {entry.setting}
            </small>

          </article>

        ))}

      </details>

    </div>
  )
}

function LabourDemo() {
  const [twin, setTwin] = useState<"A" | "B">("A")

  const entries = demoLabour(twin)

  const domain: [number, number] = [
    Date.parse("2026-12-29T07:30:00+03:00"),
    Date.parse("2026-12-29T14:30:00+03:00"),
  ]

  return (
    <div className="wl-labour-demo">

      <div className="wl-labour-demo-notice">

        <strong>SYNTHETIC DEMONSTRATION</strong>

        <p>
          Seven synthetic observation times.
          No patient observations are used or saved.
          Values are illustrative software test data.
        </p>

        <small>
          29 December 2026 / 08:00 - 14:00 EAT
        </small>

      </div>

      <div className="wl-labour-display-tools">

        <button
          type="button"
          aria-pressed={twin === "A"}
          onClick={() => setTwin("A")}
        >
          Demo Baby A
        </button>

        <button
          type="button"
          aria-pressed={twin === "B"}
          onClick={() => setTwin("B")}
        >
          Demo Baby B
        </button>

      </div>

      <LabourDisplay
        key={twin}
        entries={entries}
        domain={domain}
        fetalLabel={"Demo Baby " + twin}
        includeFetal={true}
        demo={true}
      />

    </div>
  )
}

export default function LabourMonitor({
  patientId,
  episodeId,
  babies,
}: Props) {
  const eligible = babies.filter(
    baby => baby.pregnancy_id === episodeId
  )

  const [open, setOpen] = useState(false)
  const [demoMode, setDemoMode] = useState(false)
  const [expanded, setExpanded] = useState(false)
  const [selected, setSelected] = useState("")
  const [start, setStart] = useState(todayEAT)
  const [end, setEnd] = useState(todayEAT)

  const [applied, setApplied] = useState(() => ({
    start: todayEAT(),
    end: todayEAT(),
  }))

  const [refresh, setRefresh] = useState(0)
  const [error, setError] = useState("")

  const baby = eligible.find(item => item.id === selected)

  function apply() {
    if (!validLabourWindow(start, end)) {
      setError("Select a valid start and end date.")
      return
    }

    setError("")
    setApplied({ start, end })
    setRefresh(value => value + 1)
  }

  function today() {
    const day = todayEAT()

    setStart(day)
    setEnd(day)
    setApplied({ start: day, end: day })
    setError("")
    setRefresh(value => value + 1)
  }

  return (
    <section
      className={
        open && expanded
          ? "wl-labour wl-labour-expanded"
          : "wl-labour"
      }
    >

      <div className="wl-labour-heading">

        <div>
          <h4>Labour monitoring</h4>
          <small>Digital partograph and observation timeline</small>
        </div>

        <button
          type="button"
          className="primary"
          aria-expanded={open}
          onClick={() => {
            setOpen(previous => !previous)
            setDemoMode(false)
            setExpanded(false)
          }}
        >
          {open ? "Close partograph" : "Open partograph"}
        </button>

      </div>

      {open && (
        <>

          <div className="wl-labour-notice">
            <strong>Simulation only</strong>
            <p>
              {demoMode
                ? "This view displays synthetic test observations."
                : "This view displays selected pregnancy observations."}
              It does not establish labour onset, diagnose
              progression or recommend interventions.
            </p>
          </div>

          <div className="wl-labour-display-tools">

            <button
              type="button"
              aria-pressed={expanded}
              onClick={() => setExpanded(value => !value)}
            >
              {expanded ? "Standard view" : "Expanded view"}
            </button>

            <button
              type="button"
              aria-pressed={demoMode}
              onClick={() => setDemoMode(value => !value)}
            >
              {demoMode
                ? "Return to selected pregnancy"
                : "Synthetic demonstration"}
            </button>

          </div>

          {demoMode ? (
            <LabourDemo />
          ) : (
            <>

          <label>
            Observation subject

            <select
              value={baby?.id ?? ""}
              onChange={event => setSelected(event.target.value)}
            >
              <option value="">Mother only</option>

              {eligible.map(item => (
                <option key={item.id} value={item.id}>
                  Mother + {item.identifier_label}
                  {" / Fetus "}
                  {item.fetus_number}
                </option>
              ))}
            </select>

          </label>

          <div className="wl-labour-dates">

            <label>
              From (EAT)
              <input
                type="date"
                value={start}
                onChange={e => setStart(e.target.value)}
              />
            </label>

            <label>
              To (EAT)
              <input
                type="date"
                value={end}
                onChange={e => setEnd(e.target.value)}
              />
            </label>

          </div>

          <div className="wl-labour-actions">

            <button type="button" className="primary" onClick={apply}>
              Apply dates
            </button>

            <button type="button" onClick={today}>
              Today
            </button>

            <button
              type="button"
              onClick={() => setRefresh(value => value + 1)}
            >
              Refresh
            </button>

          </div>

          {error && (
            <div className="wl-mh-error" role="alert">
              {error}
            </div>
          )}

          <small>
            Showing {applied.start} to {applied.end} / EAT
          </small>

          <LabourResults
            key={JSON.stringify([
              patientId,
              episodeId,
              baby?.id,
              applied,
              refresh,
            ])}
            patientId={patientId}
            episodeId={episodeId}
            fetusId={baby?.id ?? null}
            fetalLabel={baby
              ? baby.identifier_label + " / Fetus " + baby.fetus_number
              : ""}
            start={applied.start}
            end={applied.end}
          />

            </>
          )}

        </>
      )}

    </section>
  )
}
