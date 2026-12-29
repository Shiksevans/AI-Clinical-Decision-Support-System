import assert from "node:assert/strict"
import { readFileSync } from "node:fs"
import { Buffer } from "node:buffer"
import ts from "typescript"

const source = readFileSync(
  new URL("../src/maternityHistoryUtils.ts", import.meta.url),
  "utf8",
)

const compiled = ts.transpileModule(source, {
  compilerOptions: {
    target: ts.ScriptTarget.ES2022,
    module: ts.ModuleKind.ESNext,
  },
}).outputText

const {
  historyUrl,
  verifyHistory,
  displayReading,
  displayTime,
} = await import(
  "data:text/javascript;base64," +
  Buffer.from(compiled).toString("base64")
)

let passed = 0

function test(name, action) {
  action()
  passed++
  console.log("PASS | " + name)
}

const mother = {
  patientId: "patient-1",
  episodeId: "episode-1",
  subject: "maternal",
  fetusId: null,
}

const babyA = {
  ...mother,
  subject: "fetal",
  fetusId: "baby-a",
}

const babyB = {
  ...babyA,
  fetusId: "baby-b",
}

const reading = {
  id: "reading-1",
  code: "fetal_heart_rate",
  revision: 1,
  label: "Fetal heart rate",
  category: "Maternity",
  kind: "number",
  unit: "/min",
  number_value: "142.000",
  text_value: null,
  missing_reason: null,
  method: null,
  body_site: null,
  device: null,
  notes: null,
}

const panel = {
  panel_id: "panel-1",
  patient_id: "patient-1",
  pregnancy_id: "episode-1",
  subject_type: "fetal",
  fetus_id: "baby-a",
  observed_at: "2026-12-29T12:00:00Z",
  created_at: "2026-12-29T12:01:00Z",
  simulation_only: true,
  recorded_by: "Demo",
  setting: "Maternity",
  notes: null,
  reading_count: 1,
  readings: [reading],
}

const data = {
  patient_id: "patient-1",
  pregnancy_id: "episode-1",
  subject_type: "fetal",
  fetus_id: "baby-a",
  page: 1,
  limit: 10,
  total: 1,
  total_pages: 1,
  has_next: false,
  items: [panel],
}

function verify(value) {
  return verifyHistory(value, babyA, 1, 10)
}

function changedPanel(changes) {
  return {
    ...data,
    items: [{ ...panel, ...changes }],
  }
}

console.log("WARDLIGHT AI - MATERNITY HISTORY TESTS")

test("Maternal URL", () =>
  assert.ok(historyUrl(mother, 1, 10).includes("subject_type=maternal")))

test("Maternal identity excludes fetus", () =>
  assert.ok(!historyUrl(mother, 1, 10).includes("fetus_id")))

test("Baby A URL", () =>
  assert.ok(historyUrl(babyA, 1, 10).includes("fetus_id=baby-a")))

test("Baby B URL", () =>
  assert.ok(historyUrl(babyB, 1, 10).includes("fetus_id=baby-b")))

test("Independent twin URLs", () =>
  assert.notEqual(historyUrl(babyA, 1, 10), historyUrl(babyB, 1, 10)))

test("Missing fetal identity rejected", () =>
  assert.throws(() =>
    historyUrl({ ...babyA, fetusId: null }, 1, 10)))

test("Maternal fetal identity rejected", () =>
  assert.throws(() =>
    historyUrl({ ...mother, fetusId: "baby-a" }, 1, 10)))

test("Invalid page rejected", () =>
  assert.throws(() => historyUrl(mother, 0, 10)))

test("Excessive limit rejected", () =>
  assert.throws(() => historyUrl(mother, 1, 101)))

test("Start date included", () =>
  assert.ok(
    historyUrl(mother, 1, 10, "2026-12-01")
      .includes("start_date=2026-12-01")
  ))

test("End date included", () =>
  assert.ok(
    historyUrl(mother, 1, 10, "", "2026-12-29")
      .includes("end_date=2026-12-29")
  ))

test("Reversed dates rejected", () =>
  assert.throws(() =>
    historyUrl(mother, 1, 10, "2026-12-29", "2026-12-01")))

test("Valid observation accepted", () =>
  assert.equal(verify(data).total, 1))

test("Wrong patient rejected", () =>
  assert.throws(() => verify({ ...data, patient_id: "other" })))

test("Wrong pregnancy rejected", () =>
  assert.throws(() => verify({ ...data, pregnancy_id: "other" })))

test("Wrong twin rejected", () =>
  assert.throws(() => verifyHistory(data, babyB, 1, 10)))

test("Mixed twin panel rejected", () =>
  assert.throws(() => verify(changedPanel({ fetus_id: "baby-b" }))))

test("Wrong panel patient rejected", () =>
  assert.throws(() => verify(changedPanel({ patient_id: "other" }))))

test("Wrong panel pregnancy rejected", () =>
  assert.throws(() => verify(changedPanel({ pregnancy_id: "other" }))))

test("Non-simulation panel rejected", () =>
  assert.throws(() => verify(changedPanel({ simulation_only: false }))))

test("Reading count mismatch rejected", () =>
  assert.throws(() => verify(changedPanel({ reading_count: 2 }))))

test("Incomplete page rejected", () =>
  assert.throws(() => verify({ ...data, items: [] })))

test("Invalid revision rejected", () =>
  assert.throws(() => verify(changedPanel({
    readings: [{ ...reading, revision: 0 }],
  }))))

test("Duplicate measurement rejected", () =>
  assert.throws(() => verify(changedPanel({
    reading_count: 2,
    readings: [reading, reading],
  }))))

test("Conflicting measurement values rejected", () =>
  assert.throws(() => verify(changedPanel({
    readings: [{ ...reading, missing_reason: "Missing" }],
  }))))

test("Numeric trailing zeros removed", () =>
  assert.equal(displayReading(reading), "142"))

test("Zero preserved", () =>
  assert.equal(displayReading({ ...reading, number_value: "0.00" }), "0"))

test("Decimal precision preserved", () =>
  assert.equal(
    displayReading({ ...reading, number_value: "2.500" }),
    "2.5",
  ))

test("Text measurement displayed", () =>
  assert.equal(displayReading({
    ...reading,
    kind: "text",
    number_value: null,
    text_value: "Synthetic entry",
  }), "Synthetic entry"))

test("Missing measurement identified", () =>
  assert.equal(displayReading({
    ...reading,
    number_value: null,
    missing_reason: "Not assessed",
  }), "Not recorded"))

test("East Africa time displayed", () =>
  assert.ok(displayTime("2026-12-29T12:00:00Z").includes("15:00")))

test("East Africa midnight boundary", () =>
  assert.ok(
    displayTime("2026-12-28T21:00:00Z")
      .includes("29 December 2026")
  ))

test("Invalid timestamp handled", () =>
  assert.equal(displayTime("invalid"), "Unknown time"))

test("Empty history accepted", () =>
  assert.equal(verify({
    ...data,
    total: 0,
    total_pages: 0,
    items: [],
  }).total, 0))

test("Invalid chronology rejected", () =>
  assert.throws(() => verify({
    ...data,
    total: 2,
    items: [
      panel,
      {
        ...panel,
        panel_id: "panel-2",
        observed_at: "2026-12-30T12:00:00Z",
      },
    ],
  })))

test("Duplicate panel rejected", () =>
  assert.throws(() => verify({
    ...data,
    total: 2,
    items: [panel, panel],
  })))

test("History input remains unchanged", () => {
  const original = JSON.stringify(data)
  verify(data)
  assert.equal(JSON.stringify(data), original)
})

console.log("\nTotal maternity history tests:", passed)
console.log("ALL MATERNITY HISTORY TESTS PASSED!")
