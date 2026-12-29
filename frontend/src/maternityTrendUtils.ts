import type { HistoryTarget } from "./maternityHistoryUtils"

export type TrendPoint = {
  panel_id: string
  reading_id: string
  observed_at: string
  value: string | number | null
  missing_reason: string | null
}

export type TrendResponse = {
  patient_id: string
  pregnancy_id: string
  fetus_id: string | null
  subject_type: "maternal" | "fetal"
  code: string
  revision: number
  label: string
  unit: string
  total: number
  returned: number
  truncated: boolean
  points: TrendPoint[]
}

export type NumericPoint = {
  time: number
  value: number | null
  reason: string | null
  id: string
}

export function trendUrl(
  target: HistoryTarget,
  code: string,
  revision: number,
  start: string,
  end: string,
) {
  if (!target.patientId || !target.episodeId) {
    throw Error("Missing patient or episode identity.")
  }

  if (
    target.subject !== "maternal" &&
    target.subject !== "fetal"
  ) {
    throw Error("Invalid subject.")
  }

  if (target.subject === "fetal" && !target.fetusId) {
    throw Error("A fetal identity is required.")
  }

  if (target.subject === "maternal" && target.fetusId !== null) {
    throw Error("Invalid maternal identity.")
  }

  if (!/^[a-z][a-z0-9_]*$/.test(code)) {
    throw Error("Invalid measurement code.")
  }

  if (!Number.isSafeInteger(revision) || revision < 1) {
    throw Error("Invalid catalogue revision.")
  }

  if (start && end && start > end) {
    throw Error("Invalid date range.")
  }

  const query = new URLSearchParams({
    subject_type: target.subject,
    revision: String(revision),
    limit: "500",
  })

  if (target.fetusId) query.set("fetus_id", target.fetusId)
  if (start) query.set("start_date", start)
  if (end) query.set("end_date", end)

  return (
    "/api/patients/" + encodeURIComponent(target.patientId) +
    "/pregnancies/" + encodeURIComponent(target.episodeId) +
    "/observations/trends/" + encodeURIComponent(code) +
    "?" + query.toString()
  )
}

export function verifyTrend(
  data: TrendResponse,
  target: HistoryTarget,
  code: string,
  revision: number,
  unit: string,
): NumericPoint[] {
  if (
    !data ||
    data.patient_id !== target.patientId ||
    data.pregnancy_id !== target.episodeId ||
    data.fetus_id !== target.fetusId ||
    data.subject_type !== target.subject ||
    data.code !== code ||
    data.revision !== revision ||
    data.unit !== unit ||
    !Array.isArray(data.points) ||
    !Number.isSafeInteger(data.total) ||
    data.total < 0 ||
    data.returned !== data.points.length ||
    data.returned !== Math.min(data.total, 500) ||
    data.truncated !== (data.total > data.returned)
  ) {
    throw Error("Trend identity or measurement mismatch.")
  }

  const ids = new Set<string>()
  const panels = new Set<string>()
  let previous = -Infinity

  return data.points.map(point => {
    const time = Date.parse(point.observed_at)

    if (
      !point.reading_id ||
      !point.panel_id ||
      ids.has(point.reading_id) ||
      panels.has(point.panel_id) ||
      !Number.isFinite(time) ||
      time < previous
    ) {
      throw Error("Invalid trend chronology or duplicate reading.")
    }

    previous = time
    ids.add(point.reading_id)
    panels.add(point.panel_id)

    let value: number | null = null

    if (point.value === null) {
      if (
        typeof point.missing_reason !== "string" ||
        !point.missing_reason.trim()
      ) {
        throw Error("Missing measurement explanation.")
      }
    } else {
      if (
        !["string", "number"].includes(typeof point.value) ||
        String(point.value).trim() === "" ||
        !Number.isFinite(Number(point.value)) ||
        point.missing_reason !== null
      ) {
        throw Error("Invalid numeric measurement.")
      }

      value = Number(point.value)
    }

    return {
      time,
      value,
      reason: point.missing_reason,
      id: point.reading_id,
    }
  })
}

export function statistics(points: NumericPoint[]) {
  const values = points
    .map(point => point.value)
    .filter((value): value is number => value !== null)

  const latest = values.at(-1) ?? null
  const previous = values.at(-2) ?? null

  const change =
    latest === null || previous === null
      ? null
      : latest - previous

  const percentage =
    change === null || previous === null || previous === 0
      ? null
      : change / previous * 100

  return {
    latest,
    previous,
    change,
    percentage,
    minimum: values.length ? Math.min(...values) : null,
    maximum: values.length ? Math.max(...values) : null,
    count: values.length,
    missing: points.length - values.length,
  }
}

export function formatTrendValue(value: number | null) {
  if (value === null) return "Unavailable"

  return new Intl.NumberFormat("en-GB", {
    maximumFractionDigits: 12,
  }).format(value)
}
