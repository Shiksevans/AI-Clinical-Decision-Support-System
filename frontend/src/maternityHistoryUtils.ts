export type HistoryTarget = {
  patientId: string
  episodeId: string
  subject: "maternal" | "fetal"
  fetusId: string | null
}

export type HistoricalReading = {
  id: string
  code: string
  revision: number
  label: string
  category: string
  kind: "number" | "text"
  unit: string
  number_value: string | number | null
  text_value: string | null
  missing_reason: string | null
  method: string | null
  body_site: string | null
  device: string | null
  notes: string | null
}

export type HistoricalPanel = {
  panel_id: string
  patient_id: string
  pregnancy_id: string
  fetus_id: string | null
  subject_type: "maternal" | "fetal"
  observed_at: string
  created_at: string
  recorded_by: string
  setting: string
  notes: string | null
  simulation_only: boolean
  reading_count: number
  readings: HistoricalReading[]
}

export type HistoryPage = {
  patient_id: string
  pregnancy_id: string
  fetus_id: string | null
  subject_type: "maternal" | "fetal"
  page: number
  limit: number
  total: number
  total_pages: number
  has_next: boolean
  items: HistoricalPanel[]
}

export function historyUrl(
  target: HistoryTarget,
  page: number,
  limit: number,
  start = "",
  end = "",
) {
  if (!target.patientId || !target.episodeId) {
    throw Error("Missing patient or pregnancy identity.")
  }

  if (
    target.subject !== "maternal" &&
    target.subject !== "fetal"
  ) {
    throw Error("Invalid observation subject.")
  }

  if (target.subject === "maternal" && target.fetusId !== null) {
    throw Error("Maternal history cannot include a fetal identity.")
  }

  if (target.subject === "fetal" && !target.fetusId) {
    throw Error("Select a registered fetus.")
  }

  if (
    !Number.isSafeInteger(page) ||
    page < 1 ||
    page > 1000000 ||
    !Number.isSafeInteger(limit) ||
    limit < 1 ||
    limit > 100
  ) {
    throw Error("Invalid history pagination.")
  }

  if (start && end && start > end) {
    throw Error("Start date cannot be after end date.")
  }

  const query = new URLSearchParams({
    subject_type: target.subject,
    page: String(page),
    limit: String(limit),
  })

  if (target.fetusId) query.set("fetus_id", target.fetusId)
  if (start) query.set("start_date", start)
  if (end) query.set("end_date", end)

  return (
    "/api/patients/" + encodeURIComponent(target.patientId) +
    "/pregnancies/" + encodeURIComponent(target.episodeId) +
    "/observations?" + query.toString()
  )
}

export function verifyHistory(
  data: HistoryPage,
  target: HistoryTarget,
  page: number,
  limit: number,
) {
  if (
    !data ||
    data.patient_id !== target.patientId ||
    data.pregnancy_id !== target.episodeId ||
    data.subject_type !== target.subject ||
    data.fetus_id !== target.fetusId ||
    data.page !== page ||
    data.limit !== limit ||
    !Number.isSafeInteger(data.total) ||
    data.total < 0 ||
    data.total_pages !== Math.ceil(data.total / limit) ||
    data.has_next !== (page * limit < data.total) ||
    !Array.isArray(data.items)
  ) {
    throw Error("History identity or pagination mismatch.")
  }

  const expected = Math.max(
    0,
    Math.min(limit, data.total - (page - 1) * limit)
  )

  if (data.items.length !== expected) {
    throw Error("Incomplete observation history.")
  }

  const ids = new Set<string>()
  let previous = Infinity

  for (const item of data.items) {
    if (
      !item.panel_id ||
      ids.has(item.panel_id) ||
      item.patient_id !== target.patientId ||
      item.pregnancy_id !== target.episodeId ||
      item.subject_type !== target.subject ||
      item.fetus_id !== target.fetusId ||
      item.simulation_only !== true ||
      !Array.isArray(item.readings) ||
      item.reading_count !== item.readings.length
    ) {
      throw Error("Observation ownership or integrity mismatch.")
    }

    ids.add(item.panel_id)

    const timestamp = Date.parse(item.observed_at)

    if (!Number.isFinite(timestamp) || timestamp > previous) {
      throw Error("Invalid observation chronology.")
    }

    previous = timestamp

    const codes = new Set<string>()

    for (const reading of item.readings) {
      if (
        !reading.code ||
        codes.has(reading.code) ||
        !Number.isSafeInteger(reading.revision) ||
        reading.revision < 1
      ) {
        throw Error("Invalid historical measurement.")
      }

      codes.add(reading.code)

      const values = [
        reading.number_value,
        reading.text_value,
        reading.missing_reason,
      ].filter(value => value !== null && value !== undefined)

      if (values.length !== 1) {
        throw Error("Conflicting historical measurement values.")
      }
    }
  }

  return data
}

export function displayReading(reading: HistoricalReading) {
  if (reading.missing_reason !== null) {
    return "Not recorded"
  }

  if (reading.kind === "number") {
    if (reading.number_value === null) return "Unavailable"

    const value = String(reading.number_value)

    if (!value.includes(".")) return value

    return value.replace(/0+$/, "").replace(/\.$/, "")
  }

  return reading.text_value ?? "Unavailable"
}

export function displayTime(value: string) {
  const date = new Date(value)

  if (!Number.isFinite(date.getTime())) {
    return "Unknown time"
  }

  return new Intl.DateTimeFormat("en-GB", {
    timeZone: "Africa/Nairobi",
    day: "numeric",
    month: "long",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
    hourCycle: "h23",
  }).format(date) + " EAT"
}
