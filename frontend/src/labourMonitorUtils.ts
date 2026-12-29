import type {
  HistoricalPanel,
  HistoricalReading,
} from "./maternityHistoryUtils"

export const labourDefinitions = [
  {
    code: "cervical_dilation",
    label: "Cervical dilation",
    unit: "cm",
    stored: "cm",
    subject: "maternal",
    numeric: true,
  },
  {
    code: "cervical_effacement",
    label: "Cervical effacement",
    unit: "%",
    stored: "%",
    subject: "maternal",
    numeric: true,
  },
  {
    code: "contractions_per_ten_minutes",
    label: "Contractions per 10 minutes",
    unit: "count",
    stored: "1",
    subject: "maternal",
    numeric: true,
  },
  {
    code: "contraction_duration",
    label: "Contraction duration",
    unit: "seconds",
    stored: "s",
    subject: "maternal",
    numeric: true,
  },
  {
    code: "contraction_strength",
    label: "Contraction strength",
    unit: "",
    stored: "-",
    subject: "maternal",
    numeric: false,
  },
  {
    code: "maternal_pulse",
    label: "Maternal pulse",
    unit: "beats/min",
    stored: "/min",
    subject: "maternal",
    numeric: true,
  },
  {
    code: "fetal_heart_rate",
    label: "Fetal heart rate",
    unit: "beats/min",
    stored: "/min",
    subject: "fetal",
    numeric: true,
  },
  {
    code: "fetal_head_descent",
    label: "Fetal head descent",
    unit: "",
    stored: "-",
    subject: "fetal",
    numeric: false,
  },
  {
    code: "fetal_station",
    label: "Fetal station",
    unit: "",
    stored: "-",
    subject: "fetal",
    numeric: false,
  },
] as const

export type LabourDefinition = typeof labourDefinitions[number]

export type LabourEntry = {
  id: string
  panelId: string
  time: number
  subject: string
  recordedBy: string
  setting: string
  definition: LabourDefinition
  value: number | string | null
  missing: string | null
}

function measurementValue(
  reading: HistoricalReading,
  definition: LabourDefinition,
) {
  if (reading.unit !== definition.stored || reading.revision !== 1) {
    throw Error("Unsupported labour measurement unit or revision.")
  }

  if (reading.missing_reason !== null) {
    if (
      !reading.missing_reason.trim() ||
      reading.number_value !== null ||
      reading.text_value !== null
    ) {
      throw Error("Invalid missing measurement.")
    }

    return null
  }

  if (definition.numeric) {
    if (
      reading.kind !== "number" ||
      reading.number_value === null ||
      reading.text_value !== null ||
      String(reading.number_value).trim() === "" ||
      !Number.isFinite(Number(reading.number_value))
    ) {
      throw Error("Invalid numeric labour observation.")
    }

    return Number(reading.number_value)
  }

  if (
    reading.kind !== "text" ||
    !reading.text_value?.trim() ||
    reading.number_value !== null
  ) {
    throw Error("Invalid text labour observation.")
  }

  return reading.text_value
}

export function labourEntries(
  panels: HistoricalPanel[],
  selectedFetus: string | null,
  fetalLabel: string,
): LabourEntry[] {
  const result: LabourEntry[] = []
  const ids = new Set<string>()

  for (const panel of panels) {
    if (
      panel.simulation_only !== true ||
      !["maternal", "fetal"].includes(panel.subject_type)
    ) {
      throw Error("Invalid observation subject.")
    }

    if (
      panel.subject_type === "maternal" &&
      panel.fetus_id !== null
    ) {
      throw Error("Unexpected maternal fetal identity.")
    }

    if (
      panel.subject_type === "fetal" &&
      (!selectedFetus || panel.fetus_id !== selectedFetus)
    ) {
      throw Error("Incorrect fetal identity.")
    }

    const time = Date.parse(panel.observed_at)

    if (!Number.isFinite(time)) {
      throw Error("Invalid observation time.")
    }

    for (const reading of panel.readings) {
      const definition = labourDefinitions.find(
        item => item.code === reading.code
      )

      if (!definition) continue

      if (definition.subject !== panel.subject_type) {
        throw Error("Measurement subject mismatch.")
      }

      if (!reading.id || ids.has(reading.id)) {
        throw Error("Duplicate reading detected.")
      }

      ids.add(reading.id)

      result.push({
        id: reading.id,
        panelId: panel.panel_id,
        time,
        subject: panel.subject_type === "maternal"
          ? "Mother"
          : fetalLabel,
        recordedBy: panel.recorded_by,
        setting: panel.setting,
        definition,
        value: measurementValue(reading, definition),
        missing: reading.missing_reason,
      })
    }
  }

  return result.sort(
    (a, b) => a.time - b.time || a.id.localeCompare(b.id)
  )
}

export function labourSeries(
  entries: LabourEntry[],
  code: string,
) {
  return entries
    .filter(entry =>
      entry.definition.code === code &&
      entry.definition.numeric
    )
    .map(entry => ({
      id: entry.id,
      time: entry.time,
      value: typeof entry.value === "number"
        ? entry.value
        : null,
      missing: entry.missing,
    }))
}

export function latestLabourEntry(
  entries: LabourEntry[],
  code: string,
) {
  return entries
    .filter(entry => entry.definition.code === code)
    .at(-1)
}

export function validLabourWindow(start: string, end: string) {
  if (!start || !end) return false

  const a = Date.parse(start + "T00:00:00Z")
  const b = Date.parse(end + "T00:00:00Z")

  return (
    Number.isFinite(a) &&
    Number.isFinite(b) &&
    new Date(a).toISOString().slice(0, 10) === start &&
    new Date(b).toISOString().slice(0, 10) === end &&
    a <= b
  )
}

export function labourScale(
  code: string,
  values: number[],
) {
  const limit = code === "cervical_dilation"
    ? 10
    : code === "cervical_effacement"
      ? 100
      : null

  const outside = limit !== null &&
    values.some(value => value < 0 || value > limit)

  const domain: [number, number] | ["auto", "auto"] =
    limit === null || outside
      ? ["auto", "auto"]
      : [0, limit]

  return {
    domain,
    outside,
  }
}

export function compareLabour(
  rows: LabourEntry[],
  code: string,
) {
  const list = rows.filter(
    row => row.definition.code === code
  )

  const n = list.length
  const a = list[n - 2]
  const b = list[n - 1]

  if (
    !a ||
    !b ||
    a.value === null ||
    b.value === null ||
    a.subject !== b.subject ||
    a.time >= b.time ||
    list[n - 3]?.time === a.time
  ) {
    return null
  }

  const change =
    typeof a.value === "number" &&
    typeof b.value === "number"
      ? Number((b.value - a.value).toPrecision(12))
      : a.value === b.value
        ? "Unchanged"
        : "Changed"

  return {
    previous: a,
    change,
  }
}

export function demoLabour(
  twin: "A" | "B",
): LabourEntry[] {

  const data: Record<string, number[]> = {
    cervical_dilation: [2, 3, 4, 5, 6, 7, 8],

    cervical_effacement: [
      30, 40, 50, 70, 80, 85, 90
    ],

    contractions_per_ten_minutes: [
      1, 2, 2, 3, 4, 4, 5
    ],

    contraction_duration: [
      20, 25, 30, 40, 45, 50, 55
    ],

    maternal_pulse: [
      82, 80, 84, 84, 86, 88, 90
    ],

    fetal_heart_rate: twin === "A"
      ? [140, 144, 138, 140, 142, 146, 144]
      : [146, 148, 144, 146, 148, 150, 148],
  }

  const rows: LabourEntry[] = []

  for (let i = 0; i < 7; i++) {
    for (const definition of labourDefinitions) {

      if (!definition.numeric) continue

      const subject = definition.subject === "fetal"
        ? "Demo " + twin
        : "Demo mother"

      const panelId = subject + "-" + i

      rows.push({
        id: panelId + definition.code,
        panelId,
        subject,
        definition,
        time: Date.UTC(2026, 11, 29, 5 + i),
        value: data[definition.code][i],
        recordedBy: "Synthetic",
        setting: "Demo",
        missing: null,
      })
    }
  }

  return rows
}
