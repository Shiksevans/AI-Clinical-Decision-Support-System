
export type DateReviewInput = {
  lastMenstrualPeriod?: string | null
  estimatedDueDate?: string | null
  referenceDate?: string | null
  referenceDays?: number | null
  endDate?: string | null
  fetuses?: {
    label: string
    identifiedOn: string | null
  }[]
}

export type DateReview = {
  entries: string[]
  errors: string[]
  warnings: string[]
}

const dayMilliseconds = 86400000

const formatter = new Intl.DateTimeFormat("en-GB", {
  day: "numeric",
  month: "long",
  year: "numeric",
  timeZone: "UTC",
})

export function dateNumber(
  value: string | null | undefined
): number | null {
  if (!value || !/^\d{4}-\d{2}-\d{2}$/.test(value)) {
    return null
  }

  const d = new Date(value + "T00:00:00Z")

  if (
    !Number.isFinite(d.getTime()) ||
    d.toISOString().slice(0, 10) !== value
  ) {
    return null
  }

  return d.getTime() / dayMilliseconds
}

export function readableDate(
  value: string | null | undefined
): string {
  if (!value) return "Not recorded"

  const day = dateNumber(value)

  if (day === null) return "Invalid date"

  return formatter.format(
    new Date(day * dayMilliseconds)
  )
}

export function dayDifference(
  start: string,
  end: string
): number | null {
  const a = dateNumber(start)
  const b = dateNumber(end)

  return a === null || b === null ? null : b - a
}

export function reviewMaternityDates(
  input: DateReviewInput,
  today: string
): DateReview {
  const entries: string[] = []
  const errors: string[] = []
  const warnings: string[] = []

  const current = dateNumber(today)

  if (current === null) {
    errors.push("Unable to verify the current date.")
  }

  function inspect(
    label: string,
    value: string | null | undefined,
    allowFuture = false
  ) {
    if (!value) return null

    const day = dateNumber(value)

    if (day === null) {
      errors.push(label + " is invalid.")
      return null
    }

    entries.push(label + ": " + readableDate(value))

    if (!allowFuture && current !== null && day > current) {
      errors.push(label + " cannot be in the future.")
    }

    return day
  }

  const lmp = inspect(
    "Last menstrual period",
    input.lastMenstrualPeriod
  )

  const due = inspect(
    "Estimated due date",
    input.estimatedDueDate,
    true
  )

  const reference = inspect(
    "Dating reference",
    input.referenceDate
  )

  const end = inspect(
    "Pregnancy end",
    input.endDate
  )

  const days = input.referenceDays

  if (
    Boolean(input.referenceDate) !== (days != null)
  ) {
    errors.push(
      "Enter the dating reference and gestational age together."
    )
  }

  if (days != null) {
    if (!Number.isInteger(days) || days < 0) {
      errors.push(
        "Gestational age must be a non-negative whole number of days."
      )
    } else {
      entries.push(
        "Gestational age at reference: " +
        Math.floor(days / 7) +
        " weeks, " +
        (days % 7) +
        " days (" +
        days +
        " days)"
      )
    }
  }

  if (lmp !== null && due !== null && due <= lmp) {
    errors.push(
      "Estimated due date must follow the last menstrual period."
    )
  }

  if (lmp !== null && reference !== null && reference < lmp) {
    errors.push(
      "Dating reference precedes the last menstrual period."
    )
  }

  if (lmp !== null && end !== null && end < lmp) {
    errors.push(
      "Pregnancy end precedes the last menstrual period."
    )
  }

  if (reference !== null && end !== null && reference > end) {
    errors.push(
      "Dating reference follows the pregnancy end."
    )
  }

  if (
    lmp !== null &&
    reference !== null &&
    reference >= lmp &&
    days != null &&
    Number.isInteger(days) &&
    days >= 0
  ) {
    const difference = Math.abs(
      reference - lmp - days
    )

    if (difference > 0) {
      warnings.push(
        "Recorded gestational age differs from elapsed time " +
        "since the last menstrual period by " +
        difference +
        " day(s). Verify the dates and dating method."
      )
    }
  }

  if (
    reference !== null &&
    due !== null &&
    due < reference
  ) {
    warnings.push(
      "The estimated due date precedes the dating reference. " +
      "Review both dates."
    )
  }

  for (const fetus of input.fetuses ?? []) {
    const identified = inspect(
      fetus.label + " identification",
      fetus.identifiedOn
    )

    if (identified === null) continue

    if (lmp !== null && identified < lmp) {
      warnings.push(
        fetus.label +
        " identification precedes the last menstrual period."
      )
    }

    if (end !== null && identified > end) {
      warnings.push(
        fetus.label +
        " identification follows the pregnancy end."
      )
    }
  }

  return { entries, errors, warnings }
}
