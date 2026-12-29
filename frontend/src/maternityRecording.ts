export type Subject = "maternal" | "fetal"

export type Measurement = {
  code: string
  label: string
  category: string
  unit: string
  kind: "number" | "text"
  revision: number
  subject: Subject
  whole: boolean
}

export type Draft = {
  code: string
  value: string
  missing: boolean
  reason: string
  method: string
  device: string
  notes: string
}

export const measurements: Measurement[] = [
  {
    "code": "cervical_consistency",
    "label": "Cervical consistency",
    "category": "Maternal and obstetric examination",
    "unit": "-",
    "kind": "text",
    "revision": 1,
    "subject": "maternal",
    "whole": false
  },
  {
    "code": "cervical_dilation",
    "label": "Cervical dilation",
    "category": "Maternity",
    "unit": "cm",
    "kind": "number",
    "revision": 1,
    "subject": "maternal",
    "whole": false
  },
  {
    "code": "cervical_effacement",
    "label": "Cervical effacement",
    "category": "Maternal and obstetric examination",
    "unit": "%",
    "kind": "number",
    "revision": 1,
    "subject": "maternal",
    "whole": false
  },
  {
    "code": "cervical_position",
    "label": "Cervical position",
    "category": "Maternal and obstetric examination",
    "unit": "-",
    "kind": "text",
    "revision": 1,
    "subject": "maternal",
    "whole": false
  },
  {
    "code": "contraction_duration",
    "label": "Contraction duration",
    "category": "Maternity",
    "unit": "s",
    "kind": "number",
    "revision": 1,
    "subject": "maternal",
    "whole": false
  },
  {
    "code": "contraction_strength",
    "label": "Contraction strength",
    "category": "Maternity",
    "unit": "-",
    "kind": "text",
    "revision": 1,
    "subject": "maternal",
    "whole": false
  },
  {
    "code": "contractions_per_ten_minutes",
    "label": "Contractions per ten minutes",
    "category": "Maternity",
    "unit": "1",
    "kind": "number",
    "revision": 1,
    "subject": "maternal",
    "whole": true
  },
  {
    "code": "fundal_height",
    "label": "Fundal height",
    "category": "Maternity",
    "unit": "cm",
    "kind": "number",
    "revision": 1,
    "subject": "maternal",
    "whole": false
  },
  {
    "code": "gestational_age",
    "label": "Gestational age",
    "category": "Maternity",
    "unit": "d",
    "kind": "number",
    "revision": 1,
    "subject": "maternal",
    "whole": true
  },
  {
    "code": "lochia",
    "label": "Lochia",
    "category": "Maternity",
    "unit": "-",
    "kind": "text",
    "revision": 1,
    "subject": "maternal",
    "whole": false
  },
  {
    "code": "maternal_abdominal_examination",
    "label": "Maternal abdominal examination",
    "category": "Maternal and obstetric examination",
    "unit": "-",
    "kind": "text",
    "revision": 1,
    "subject": "maternal",
    "whole": false
  },
  {
    "code": "maternal_epigastric_pain",
    "label": "Maternal epigastric pain",
    "category": "Maternal and obstetric examination",
    "unit": "-",
    "kind": "text",
    "revision": 1,
    "subject": "maternal",
    "whole": false
  },
  {
    "code": "maternal_fluid_leakage",
    "label": "Maternal fluid leakage",
    "category": "Maternal and obstetric examination",
    "unit": "-",
    "kind": "text",
    "revision": 1,
    "subject": "maternal",
    "whole": false
  },
  {
    "code": "maternal_headache",
    "label": "Maternal headache documentation",
    "category": "Maternal and obstetric examination",
    "unit": "-",
    "kind": "text",
    "revision": 1,
    "subject": "maternal",
    "whole": false
  },
  {
    "code": "maternal_pulse",
    "label": "Maternal pulse",
    "category": "Maternity",
    "unit": "/min",
    "kind": "number",
    "revision": 1,
    "subject": "maternal",
    "whole": false
  },
  {
    "code": "maternal_visual_symptoms",
    "label": "Maternal visual symptoms",
    "category": "Maternal and obstetric examination",
    "unit": "-",
    "kind": "text",
    "revision": 1,
    "subject": "maternal",
    "whole": false
  },
  {
    "code": "membrane_status",
    "label": "Membrane status",
    "category": "Maternity",
    "unit": "-",
    "kind": "text",
    "revision": 1,
    "subject": "maternal",
    "whole": false
  },
  {
    "code": "uterine_resting_tone",
    "label": "Uterine resting tone during labour",
    "category": "Maternal and obstetric examination",
    "unit": "-",
    "kind": "text",
    "revision": 1,
    "subject": "maternal",
    "whole": false
  },
  {
    "code": "uterine_tenderness",
    "label": "Uterine tenderness",
    "category": "Maternal and obstetric examination",
    "unit": "-",
    "kind": "text",
    "revision": 1,
    "subject": "maternal",
    "whole": false
  },
  {
    "code": "uterine_tone",
    "label": "Uterine tone",
    "category": "Maternity",
    "unit": "-",
    "kind": "text",
    "revision": 1,
    "subject": "maternal",
    "whole": false
  },
  {
    "code": "vaginal_bleeding",
    "label": "Vaginal bleeding",
    "category": "Maternity",
    "unit": "-",
    "kind": "text",
    "revision": 1,
    "subject": "maternal",
    "whole": false
  },
  {
    "code": "estimated_fetal_weight",
    "label": "Estimated fetal weight",
    "category": "Fetal ultrasound and growth",
    "unit": "g",
    "kind": "number",
    "revision": 1,
    "subject": "fetal",
    "whole": false
  },
  {
    "code": "fetal_abdominal_circumference",
    "label": "Fetal ultrasound abdominal circumference",
    "category": "Fetal ultrasound and growth",
    "unit": "mm",
    "kind": "number",
    "revision": 1,
    "subject": "fetal",
    "whole": false
  },
  {
    "code": "fetal_biparietal_diameter",
    "label": "Fetal biparietal diameter",
    "category": "Fetal ultrasound and growth",
    "unit": "mm",
    "kind": "number",
    "revision": 1,
    "subject": "fetal",
    "whole": false
  },
  {
    "code": "fetal_caput",
    "label": "Caput",
    "category": "Fetal examination",
    "unit": "-",
    "kind": "text",
    "revision": 1,
    "subject": "fetal",
    "whole": false
  },
  {
    "code": "fetal_crown_rump_length",
    "label": "Fetal crown-rump length",
    "category": "Fetal ultrasound and growth",
    "unit": "mm",
    "kind": "number",
    "revision": 1,
    "subject": "fetal",
    "whole": false
  },
  {
    "code": "fetal_femur_length",
    "label": "Fetal femur length",
    "category": "Fetal ultrasound and growth",
    "unit": "mm",
    "kind": "number",
    "revision": 1,
    "subject": "fetal",
    "whole": false
  },
  {
    "code": "fetal_head_circumference",
    "label": "Fetal ultrasound head circumference",
    "category": "Fetal ultrasound and growth",
    "unit": "mm",
    "kind": "number",
    "revision": 1,
    "subject": "fetal",
    "whole": false
  },
  {
    "code": "fetal_head_descent",
    "label": "Fetal head descent",
    "category": "Fetal examination",
    "unit": "-",
    "kind": "text",
    "revision": 1,
    "subject": "fetal",
    "whole": false
  },
  {
    "code": "fetal_heart_rate",
    "label": "Fetal heart rate",
    "category": "Maternity",
    "unit": "/min",
    "kind": "number",
    "revision": 1,
    "subject": "fetal",
    "whole": false
  },
  {
    "code": "fetal_lie",
    "label": "Fetal lie",
    "category": "Fetal examination",
    "unit": "-",
    "kind": "text",
    "revision": 1,
    "subject": "fetal",
    "whole": false
  },
  {
    "code": "fetal_moulding",
    "label": "Fetal skull moulding",
    "category": "Fetal examination",
    "unit": "-",
    "kind": "text",
    "revision": 1,
    "subject": "fetal",
    "whole": false
  },
  {
    "code": "fetal_movement",
    "label": "Fetal movement",
    "category": "Maternity",
    "unit": "-",
    "kind": "text",
    "revision": 1,
    "subject": "fetal",
    "whole": false
  },
  {
    "code": "fetal_movement_count",
    "label": "Fetal movement count",
    "category": "Fetal examination",
    "unit": "1",
    "kind": "number",
    "revision": 1,
    "subject": "fetal",
    "whole": true
  },
  {
    "code": "fetal_movement_observation_duration",
    "label": "Fetal movement observation duration",
    "category": "Fetal examination",
    "unit": "min",
    "kind": "number",
    "revision": 1,
    "subject": "fetal",
    "whole": false
  },
  {
    "code": "fetal_occipitofrontal_diameter",
    "label": "Fetal occipitofrontal diameter",
    "category": "Fetal ultrasound and growth",
    "unit": "mm",
    "kind": "number",
    "revision": 1,
    "subject": "fetal",
    "whole": false
  },
  {
    "code": "fetal_position",
    "label": "Fetal position",
    "category": "Fetal examination",
    "unit": "-",
    "kind": "text",
    "revision": 1,
    "subject": "fetal",
    "whole": false
  },
  {
    "code": "fetal_presentation",
    "label": "Fetal presentation",
    "category": "Maternity",
    "unit": "-",
    "kind": "text",
    "revision": 1,
    "subject": "fetal",
    "whole": false
  },
  {
    "code": "fetal_station",
    "label": "Fetal station",
    "category": "Fetal examination",
    "unit": "-",
    "kind": "text",
    "revision": 1,
    "subject": "fetal",
    "whole": false
  },
  {
    "code": "fetal_ultrasound_findings",
    "label": "Fetal ultrasound examination notes",
    "category": "Fetal ultrasound and growth",
    "unit": "-",
    "kind": "text",
    "revision": 1,
    "subject": "fetal",
    "whole": false
  },
  {
    "code": "fhr_accelerations",
    "label": "Fetal heart rate accelerations",
    "category": "Fetal heart monitoring",
    "unit": "-",
    "kind": "text",
    "revision": 1,
    "subject": "fetal",
    "whole": false
  },
  {
    "code": "fhr_baseline",
    "label": "Baseline fetal heart rate",
    "category": "Fetal heart monitoring",
    "unit": "/min",
    "kind": "number",
    "revision": 1,
    "subject": "fetal",
    "whole": false
  },
  {
    "code": "fhr_baseline_variability",
    "label": "Baseline fetal heart rate variability",
    "category": "Fetal heart monitoring",
    "unit": "/min",
    "kind": "number",
    "revision": 1,
    "subject": "fetal",
    "whole": false
  },
  {
    "code": "fhr_deceleration_duration",
    "label": "Fetal heart rate deceleration duration",
    "category": "Fetal heart monitoring",
    "unit": "s",
    "kind": "number",
    "revision": 1,
    "subject": "fetal",
    "whole": false
  },
  {
    "code": "fhr_deceleration_type",
    "label": "Fetal heart rate deceleration type",
    "category": "Fetal heart monitoring",
    "unit": "-",
    "kind": "text",
    "revision": 1,
    "subject": "fetal",
    "whole": false
  },
  {
    "code": "fhr_decelerations",
    "label": "Fetal heart rate decelerations",
    "category": "Fetal heart monitoring",
    "unit": "-",
    "kind": "text",
    "revision": 1,
    "subject": "fetal",
    "whole": false
  },
  {
    "code": "fhr_monitoring_duration",
    "label": "Fetal heart rate monitoring duration",
    "category": "Fetal heart monitoring",
    "unit": "min",
    "kind": "number",
    "revision": 1,
    "subject": "fetal",
    "whole": false
  },
  {
    "code": "fhr_monitoring_method",
    "label": "Fetal heart rate monitoring method",
    "category": "Fetal heart monitoring",
    "unit": "-",
    "kind": "text",
    "revision": 1,
    "subject": "fetal",
    "whole": false
  },
  {
    "code": "fhr_signal_loss",
    "label": "Fetal heart rate signal loss",
    "category": "Fetal heart monitoring",
    "unit": "%",
    "kind": "number",
    "revision": 1,
    "subject": "fetal",
    "whole": false
  },
  {
    "code": "fhr_trace_quality",
    "label": "Fetal heart rate trace quality",
    "category": "Fetal heart monitoring",
    "unit": "-",
    "kind": "text",
    "revision": 1,
    "subject": "fetal",
    "whole": false
  }
]

export function available(subject: Subject) {
  return measurements.filter(item => item.subject === subject)
}

export function newDraft(code: string): Draft {
  return {
    code,
    value: "",
    missing: false,
    reason: "",
    method: "",
    device: "",
    notes: "",
  }
}

export function eatNow(now = new Date()) {
  return new Date(now.getTime() + 3 * 3600000)
    .toISOString()
    .slice(0, 16)
}

export function eatTimestamp(value: string) {
  if (!/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}$/.test(value)) {
    throw Error("Select a valid observation date and time.")
  }

  const timestamp = value + ":00+03:00"
  const date = new Date(timestamp)

  if (
    !Number.isFinite(date.getTime()) ||
    eatNow(date) !== value
  ) {
    throw Error("Invalid observation date or time.")
  }

  return timestamp
}

export function makeReading(
  subject: Subject,
  draft: Draft,
) {
  const item = available(subject).find(
    definition => definition.code === draft.code
  )

  if (!item) {
    throw Error("Measurement unavailable for this subject.")
  }

  const value = draft.value.trim()
  const reason = draft.reason.trim()

  const common = {
    code: item.code,
    revision: item.revision,
    unit: item.unit,
    method: draft.method.trim() || null,
    device: draft.device.trim() || null,
    notes: draft.notes.trim() || null,
  }

  if (draft.missing) {
    if (!reason || reason.length > 200) {
      throw Error(item.label + ": provide a missing reason.")
    }

    if (value) {
      throw Error(item.label + ": clear the recorded value.")
    }

    return {
      ...common,
      missing_reason: reason,
    }
  }

  if (!value) {
    throw Error(item.label + ": enter a value.")
  }

  if (item.kind === "text") {
    if (value.length > 4000) {
      throw Error(item.label + ": text is too long.")
    }

    return {
      ...common,
      text_value: value,
    }
  }

  if (!/^\d+(?:\.\d+)?$/.test(value)) {
    throw Error(item.label + ": enter a non-negative number.")
  }

  const number = Number(value)

  if (!Number.isFinite(number)) {
    throw Error(item.label + ": invalid number.")
  }

  if (item.whole && !Number.isInteger(number)) {
    throw Error(item.label + ": enter a whole number.")
  }

  if (item.unit === "%" && number > 100) {
    throw Error(item.label + ": percentage cannot exceed 100.")
  }

  const [integer, fraction = ""] = value.split(".")

  if (
    integer.replace(/^0+/, "").length > 18 ||
    fraction.length > 12
  ) {
    throw Error(item.label + ": excessive numeric precision.")
  }

  return {
    ...common,
    number_value: value,
  }
}

export function makePanel(
  subject: Subject,
  fetusId: string | null,
  recordedBy: string,
  setting: string,
  observedAt: string,
  notes: string,
  drafts: Draft[],
) {
  if (subject !== "maternal" && subject !== "fetal") {
    throw Error("Invalid subject.")
  }

  if (subject === "maternal" && fetusId !== null) {
    throw Error("Maternal observations cannot have a fetus.")
  }

  if (subject === "fetal" && !fetusId?.trim()) {
    throw Error("A registered fetal identity is required.")
  }

  if (!recordedBy.trim() || recordedBy.trim().length > 120) {
    throw Error("Enter the recorder's name.")
  }

  if (!setting.trim() || setting.trim().length > 100) {
    throw Error("Enter the care setting.")
  }

  if (notes.trim().length > 3000) {
    throw Error("Observation notes are too long.")
  }

  if (!drafts.length) {
    throw Error("Add at least one measurement.")
  }

  if (new Set(drafts.map(item => item.code)).size !== drafts.length) {
    throw Error("Duplicate measurements are not allowed.")
  }

  const timestamp = eatTimestamp(observedAt)

  if (new Date(timestamp).getTime() > Date.now()) {
    throw Error("Observation time cannot be in the future.")
  }

  return {
    subject_type: subject,
    fetus_id: fetusId,
    recorded_by: recordedBy.trim(),
    setting: setting.trim(),
    observed_at: timestamp,
    notes: notes.trim() || null,
    simulation_only: true,
    readings: drafts.map(item => makeReading(subject, item)),
  }
}
