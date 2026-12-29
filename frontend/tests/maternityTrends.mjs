import assert from "node:assert/strict"
import { readFileSync } from "node:fs"
import { Buffer } from "node:buffer"
import ts from "typescript"

const source = readFileSync(
  new URL("../src/maternityTrendUtils.ts", import.meta.url),
  "utf8",
)

const compiled = ts.transpileModule(source, {
  compilerOptions: {
    target: ts.ScriptTarget.ES2022,
    module: ts.ModuleKind.ESNext,
  },
}).outputText

const {
  trendUrl,
  verifyTrend,
  statistics,
  formatTrendValue,
} = await import(
  "data:text/javascript;base64," +
  Buffer.from(compiled).toString("base64")
)

let passed = 0

function test(name, fn) {
  fn()
  passed++
  console.log("PASS | " + name)
}

const target = {
  patientId: "patient",
  episodeId: "episode",
  subject: "fetal",
  fetusId: "baby-a",
}

const code = "fetal_heart_rate"

function point(value, index) {
  return {
    panel_id: "panel-" + index,
    reading_id: "reading-" + index,
    observed_at: new Date(
      Date.UTC(2026, 11, 20, index)
    ).toISOString(),
    value,
    missing_reason: value === null ? "Unavailable" : null,
  }
}

function response(values) {
  return {
    patient_id: "patient",
    pregnancy_id: "episode",
    subject_type: "fetal",
    fetus_id: "baby-a",
    code,
    label: "Fetal heart rate",
    revision: 1,
    unit: "/min",
    total: values.length,
    returned: values.length,
    truncated: false,
    points: values.map(point),
  }
}

function verify(data) {
  return verifyTrend(data, target, code, 1, "/min")
}

function stats(values) {
  return statistics(verify(response(values)))
}

const sample = response([130, 140, 150])

test("Empty history", () =>
  assert.equal(stats([]).count, 0))

test("Single observation", () =>
  assert.equal(stats([142]).latest, 142))

test("Single observation has no change", () =>
  assert.equal(stats([142]).change, null))

test("Previous value", () =>
  assert.equal(stats([130, 140]).previous, 130))

test("Positive change", () =>
  assert.equal(stats([130, 140]).change, 10))

test("Negative change", () =>
  assert.equal(stats([150, 140]).change, -10))

test("Unchanged measurement", () =>
  assert.equal(stats([140, 140]).change, 0))

test("Percentage increase", () =>
  assert.equal(stats([100, 120]).percentage, 20))

test("Percentage decrease", () =>
  assert.equal(stats([100, 80]).percentage, -20))

test("Zero denominator protected", () =>
  assert.equal(stats([0, 10]).percentage, null))

test("Zero preserved", () =>
  assert.equal(stats([0]).latest, 0))

test("Minimum value", () =>
  assert.equal(stats([150, 120, 130]).minimum, 120))

test("Maximum value", () =>
  assert.equal(stats([150, 120, 130]).maximum, 150))

test("Missing measurement counted", () =>
  assert.equal(stats([120, null, 140]).missing, 1))

test("Missing measurement gap retained", () =>
  assert.equal(verify(response([120, null, 140]))[1].value, null))

test("Missing values excluded from minimum", () =>
  assert.equal(stats([120, null, 140]).minimum, 120))

test("All missing values", () =>
  assert.equal(stats([null, null]).latest, null))

test("Last available measurement", () =>
  assert.equal(stats([130, 140, null]).latest, 140))

test("Numeric string accepted", () =>
  assert.equal(stats(["142.50"]).latest, 142.5))

test("Invalid numeric string rejected", () =>
  assert.throws(() => stats(["abc"])))

test("Wrong twin rejected", () =>
  assert.throws(() => verify({ ...sample, fetus_id: "baby-b" })))

test("Wrong patient rejected", () =>
  assert.throws(() => verify({ ...sample, patient_id: "other" })))

test("Wrong pregnancy rejected", () =>
  assert.throws(() => verify({ ...sample, pregnancy_id: "other" })))

test("Wrong measurement rejected", () =>
  assert.throws(() => verify({ ...sample, code: "maternal_pulse" })))

test("Wrong unit rejected", () =>
  assert.throws(() => verify({ ...sample, unit: "g" })))

test("Wrong revision rejected", () =>
  assert.throws(() => verify({ ...sample, revision: 2 })))

test("Incorrect returned count rejected", () =>
  assert.throws(() => verify({ ...sample, returned: 1 })))

test("Incorrect truncation rejected", () =>
  assert.throws(() => verify({ ...sample, truncated: true })))

test("Descending chronology rejected", () =>
  assert.throws(() => verify({
    ...sample,
    points: [...sample.points].reverse(),
  })))

test("Duplicate reading rejected", () =>
  assert.throws(() => verify({
    ...sample,
    points: [
      sample.points[0],
      sample.points[0],
      sample.points[2],
    ],
  })))

test("Missing reason required", () => {
  const data = response([null])
  data.points[0].missing_reason = null
  assert.throws(() => verify(data))
})

test("Fetal URL contains identity", () =>
  assert.ok(
    trendUrl(target, code, 1, "", "").includes("fetus_id=baby-a")
  ))

test("Missing fetal identity rejected", () =>
  assert.throws(() =>
    trendUrl({ ...target, fetusId: null }, code, 1, "", "")))

test("Reversed dates rejected", () =>
  assert.throws(() =>
    trendUrl(target, code, 1, "2026-12-29", "2026-12-01")))

test("Unknown value formatting", () =>
  assert.equal(formatTrendValue(null), "Unavailable"))

test("Decimal formatting", () =>
  assert.equal(formatTrendValue(142.5), "142.5"))

test("Original response preserved", () => {
  const original = JSON.stringify(sample)
  verify(sample)
  assert.equal(JSON.stringify(sample), original)
})

console.log("\nTotal maternity trend tests:", passed)
console.log("ALL MATERNITY TREND TESTS PASSED!")
