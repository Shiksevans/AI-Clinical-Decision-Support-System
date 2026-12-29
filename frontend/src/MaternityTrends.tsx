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
  available,
  type Measurement,
} from "./maternityRecording"

import {
  displayTime,
  type HistoryTarget,
} from "./maternityHistoryUtils"

import {
  formatTrendValue,
  statistics,
  trendUrl,
  verifyTrend,
  type NumericPoint,
} from "./maternityTrendUtils"

type Props = {
  target: HistoryTarget
  label: string
  start: string
  end: string
}

type ChartProps = Props & {
  measurement: Measurement
}

function trendUnit(code: string, unit: string) {
  if (unit === "1" || unit === "-") return ""

  if (
    unit === "/min" &&
    ["maternal_pulse", "fetal_heart_rate"].includes(code)
  ) {
    return "beats/min"
  }

  return unit
}

function shortTime(value: number) {
  return new Intl.DateTimeFormat("en-GB", {
    timeZone: "Africa/Nairobi",
    day: "2-digit",
    month: "short",
    hour: "2-digit",
    minute: "2-digit",
    hourCycle: "h23",
  }).format(new Date(value))
}

function signed(value: number | null) {
  if (value === null) return "Unavailable"

  return (value > 0 ? "+" : "") + formatTrendValue(value)
}

function ChartResults({
  target,
  label,
  start,
  end,
  measurement,
}: ChartProps) {
  const [points, setPoints] = useState<NumericPoint[]>()
  const [error, setError] = useState("")
  const [total, setTotal] = useState(0)

  const {
    patientId,
    episodeId,
    subject,
    fetusId,
  } = target

  const { code, revision, unit } = measurement

  useEffect(() => {
    let active = true
    const controller = new AbortController()

    async function load() {
      try {
        const identity = {
          patientId,
          episodeId,
          subject,
          fetusId,
        }

        const url = trendUrl(
          identity, code, revision, start, end,
        )

        const response = await fetch(url, {
          cache: "no-store",
          signal: controller.signal,
        })

        if (!response.ok) {
          throw Error("Unable to retrieve measurement trends.")
        }

        const data = await response.json()

        const verified = verifyTrend(
          data, identity, code, revision, unit,
        )

        if (active) {
          setTotal(data.total)
          setPoints(verified)
        }
      } catch (problem) {
        if (active && !controller.signal.aborted) {
          setError(
            problem instanceof Error
              ? problem.message
              : "Unable to load chart."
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
    subject,
    fetusId,
    code,
    revision,
    unit,
    start,
    end,
  ])

  if (error) {
    return <div role="alert" className="wl-mh-error">{error}</div>
  }

  if (!points) {
    return <p role="status">Loading measurement trends...</p>
  }

  if (!points.length) {
    return (
      <p className="wl-mh-empty">
        No readings for this measurement and date range.
      </p>
    )
  }

  const stats = statistics(points)

  const suffix = trendUnit(code, unit)

  const colour = subject === "maternal"
    ? "#46ddc4"
    : "#b69aff"

  const firstTime = points[0].time
  const lastTime = points[points.length - 1].time

  const domain: [number, number] =
    firstTime === lastTime
      ? [firstTime - 3600000, lastTime + 3600000]
      : [firstTime, lastTime]

  const metrics = [
    ["Latest recorded", formatTrendValue(stats.latest)],
    ["Previous recorded", formatTrendValue(stats.previous)],
    ["Minimum", formatTrendValue(stats.minimum)],
    ["Maximum", formatTrendValue(stats.maximum)],
    ["Change", signed(stats.change)],
    [
      "Percentage change",
      stats.percentage === null
        ? "Unavailable"
        : signed(Number(stats.percentage.toFixed(2))) + "%",
    ],
  ]

  return (
    <div className="wl-mt-results">

      <div className="wl-mt-heading">
        <strong>{label}</strong>
        <small>
          {stats.count} recorded / {stats.missing} missing
        </small>
      </div>

      <div className="wl-mt-measurement">
        {measurement.label}
        {suffix ? " (" + suffix + ")" : ""}
      </div>

      {total > points.length && (
        <p className="wl-mt-notice">
          Showing the latest {points.length} of {total} observations.
          Statistics apply to the displayed window.
        </p>
      )}

      {stats.count > 0 && (
        <div className="wl-mt-chart">

          <ResponsiveContainer width="100%" height={280}>

            <LineChart
              data={points}
              margin={{ top: 20, right: 22, bottom: 16, left: 0 }}
            >
              <CartesianGrid
                stroke="#30455e"
                strokeDasharray="4 5"
                vertical={false}
              />

              <XAxis
                dataKey="time"
                type="number"
                scale="time"
                domain={domain}
                tickFormatter={shortTime}
                tick={{ fill: "#a8bfd7", fontSize: 10 }}
                stroke="#405775"
                minTickGap={40}
                height={46}
              />

              <YAxis
                domain={["auto", "auto"]}
                tick={{ fill: "#a8bfd7", fontSize: 11 }}
                stroke="#405775"
                width={58}
              />

              <Tooltip
                filterNull={false}
                labelFormatter={value =>
                  displayTime(new Date(Number(value)).toISOString())
                }
                formatter={value => [
                  value == null
                    ? "Not recorded"
                    : formatTrendValue(Number(value)) + " " + suffix,
                  measurement.label,
                ]}
                contentStyle={{
                  background: "#102136",
                  border: "1px solid #3d5874",
                  borderRadius: "12px",
                  color: "#eff6ff",
                  fontSize: "13px",
                }}
                labelStyle={{ color: "#c9ddef" }}
                cursor={{ stroke: "#6382a4" }}
              />

              <Line
                type="linear"
                dataKey="value"
                stroke={colour}
                strokeWidth={3}
                connectNulls={false}
                dot={{
                  r: 4,
                  fill: colour,
                  stroke: "#102136",
                  strokeWidth: 2,
                }}
                activeDot={{ r: 7 }}
                isAnimationActive={false}
              />

            </LineChart>

          </ResponsiveContainer>

        </div>
      )}

      {stats.count === 1 && (
        <p className="wl-mt-notice">
          One recorded measurement. Another recorded value
          is needed to calculate a change.
        </p>
      )}

      {stats.count === 0 && (
        <p className="wl-mt-notice">
          All observations in this period have missing values.
        </p>
      )}

      {points.at(-1)?.value === null && (
        <p className="wl-mt-notice">
          The most recent observation is missing.
          Summary values use available numeric readings.
        </p>
      )}

      <div className="wl-mt-grid">

        {metrics.map(([name, value]) => (
          <div key={name}>
            <small>{name}</small>
            <strong>{value}</strong>
          </div>
        ))}

      </div>

      <p>
        Changes compare the two most recent available numeric
        readings. Missing observations remain gaps.
      </p>

      <details className="wl-mt-table">

        <summary>
          View measurement timeline ({points.length})
        </summary>

        <div className="wl-mt-timeline">

          {[...points].reverse().map(point => (
            <div key={point.id}>
              <small>
                {displayTime(new Date(point.time).toISOString())}
              </small>

              <strong>
                {point.value === null
                  ? "Not recorded"
                  : formatTrendValue(point.value) + " " + suffix}
              </strong>

              {point.reason && <p>{point.reason}</p>}
            </div>
          ))}

        </div>

      </details>

      <small>
        Simulation only. Descriptive measurements without
        automated clinical interpretation.
      </small>

    </div>
  )
}

export default function MaternityTrends(props: Props) {
  const [open, setOpen] = useState(false)

  const definitions = available(props.target.subject)
    .filter(item => item.kind === "number")
    .sort((a, b) => a.label.localeCompare(b.label))

  const preferred = props.target.subject === "maternal"
    ? "maternal_pulse"
    : "fetal_heart_rate"

  const [selected, setSelected] = useState(preferred)

  const measurement = definitions.find(
    item => item.code === selected
  ) ?? definitions[0]

  return (
    <section className="wl-mt">

      <div className="wl-mt-heading">
        <strong>Measurement trends</strong>

        <button
          type="button"
          aria-expanded={open}
          onClick={() => setOpen(previous => !previous)}
        >
          {open ? "Hide trends" : "View trends"}
        </button>
      </div>

      {open && measurement && (
        <>

          <label>
            Select measurement

            <select
              value={measurement.code}
              onChange={e => setSelected(e.target.value)}
            >
              {definitions.map(item => (
                <option key={item.code} value={item.code}>
                  {item.label}
                  {trendUnit(item.code, item.unit)
                        ? " (" + trendUnit(item.code, item.unit) + ")"
                        : ""}
                </option>
              ))}
            </select>

          </label>

          <ChartResults
            key={JSON.stringify([
              props.target,
              measurement.code,
              measurement.revision,
              props.start,
              props.end,
            ])}
            {...props}
            measurement={measurement}
          />

        </>
      )}

    </section>
  )
}
