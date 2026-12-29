import assert from "node:assert/strict"
import { readFileSync } from "node:fs"
import { Buffer } from "node:buffer"
import ts from "typescript"

const source = readFileSync(
  new URL("../src/maternityRecording.ts", import.meta.url),
  "utf8",
)

const compiled = ts.transpileModule(source, {
  compilerOptions: {
    target: ts.ScriptTarget.ES2022,
    module: ts.ModuleKind.ESNext,
  },
}).outputText

const mod = await import(
  "data:text/javascript;base64," +
  Buffer.from(compiled).toString("base64")
)

const {
  measurements,
  available,
  makePanel,
  makeReading,
  newDraft,
  eatNow,
  eatTimestamp,
} = mod

let passed = 0

function test(name, fn) {
  fn()
  passed++
  console.log("PASS | " + name)
}

function draft(code, value) {
  return { ...newDraft(code), value }
}

const fetal = draft("fetal_heart_rate", "140")
const maternal = draft("maternal_pulse", "82")
const time = "2024-10-10T12:00"
const baby = "11111111-1111-4111-8111-111111111111"

function panel(subject, id, readings) {
  return makePanel(
    subject, id, "Demo reviewer",
    "Maternity", time, "", readings
  )
}

console.log("WARDLIGHT AI - MATERNITY RECORDING TESTS")

test("50 eligible definitions", () =>
  assert.equal(measurements.length, 50))

test("21 maternal definitions", () =>
  assert.equal(available("maternal").length, 21))

test("29 fetal definitions", () =>
  assert.equal(available("fetal").length, 29))

test("Unique measurement codes", () =>
  assert.equal(new Set(measurements.map(x => x.code)).size, 50))

test("Maternal classifications isolated", () =>
  assert.ok(available("maternal").every(x => x.subject === "maternal")))

test("Fetal classifications isolated", () =>
  assert.ok(available("fetal").every(x => x.subject === "fetal")))

test("Valid maternal panel", () =>
  assert.equal(panel("maternal", null, [maternal]).fetus_id, null))

test("Valid fetal panel", () =>
  assert.equal(panel("fetal", baby, [fetal]).fetus_id, baby))

test("Simulation required", () =>
  assert.equal(panel("fetal", baby, [fetal]).simulation_only, true))

test("Maternal fetal identity rejected", () =>
  assert.throws(() => panel("maternal", baby, [maternal])))

test("Missing fetal identity rejected", () =>
  assert.throws(() => panel("fetal", null, [fetal])))

test("Cross-subject fetal measurement rejected", () =>
  assert.throws(() => panel("maternal", null, [fetal])))

test("Cross-subject maternal measurement rejected", () =>
  assert.throws(() => panel("fetal", baby, [maternal])))

test("Duplicate measurement rejected", () =>
  assert.throws(() => panel("fetal", baby, [fetal, fetal])))

test("Empty measurement panel rejected", () =>
  assert.throws(() => panel("fetal", baby, [])))

test("Negative measurement rejected", () =>
  assert.throws(() =>
    makeReading("fetal", draft("fetal_heart_rate", "-1"))))

test("Zero value preserved", () =>
  assert.equal(
    makeReading("fetal", draft("fetal_heart_rate", "0")).number_value,
    "0",
  ))

test("Invalid numeric text rejected", () =>
  assert.throws(() =>
    makeReading("fetal", draft("fetal_heart_rate", "abc"))))

test("Missing reason required", () =>
  assert.throws(() =>
    makeReading("fetal", {
      ...newDraft("fetal_heart_rate"),
      missing: true,
    })))

test("Missing reason preserved", () =>
  assert.equal(
    makeReading("fetal", {
      ...newDraft("fetal_heart_rate"),
      missing: true,
      reason: "Not assessed",
    }).missing_reason,
    "Not assessed",
  ))

test("Missing and recorded value rejected", () =>
  assert.throws(() =>
    makeReading("fetal", {
      ...fetal,
      missing: true,
      reason: "Unavailable",
    })))

test("Text observation preserved", () =>
  assert.equal(
    makeReading("fetal", draft("fetal_lie", "Synthetic")).text_value,
    "Synthetic",
  ))

test("Blank text rejected", () =>
  assert.throws(() =>
    makeReading("fetal", draft("fetal_lie", "   "))))

test("Percentage upper limit enforced", () =>
  assert.throws(() =>
    makeReading("fetal", draft("fhr_signal_loss", "101"))))

test("Fractional movement count rejected", () =>
  assert.throws(() =>
    makeReading("fetal", draft("fetal_movement_count", "1.5"))))

test("Unknown code rejected", () =>
  assert.throws(() =>
    makeReading("fetal", draft("unknown_code", "1"))))

test("East Africa time conversion", () =>
  assert.equal(
    eatNow(new Date("2024-10-09T21:00:00Z")),
    "2024-10-10T00:00",
  ))

test("Timezone offset recorded", () =>
  assert.equal(
    eatTimestamp(time),
    "2024-10-10T12:00:00+03:00",
  ))

test("Invalid calendar date rejected", () =>
  assert.throws(() => eatTimestamp("2025-02-29T12:00")))

test("Leap year supported", () =>
  assert.equal(
    eatTimestamp("2024-02-29T12:00"),
    "2024-02-29T12:00:00+03:00",
  ))

test("Missing recorder rejected", () =>
  assert.throws(() =>
    makePanel("fetal", baby, "", "Maternity", time, "", [fetal])))

test("Missing setting rejected", () =>
  assert.throws(() =>
    makePanel("fetal", baby, "Demo", "", time, "", [fetal])))

test("Future observation rejected", () =>
  assert.throws(() =>
    makePanel(
      "fetal", baby, "Demo", "Maternity",
      "2099-01-01T12:00", "", [fetal],
    )))

test("Measurement revision preserved", () =>
  assert.equal(
    makeReading("fetal", fetal).revision,
    measurements.find(x => x.code === fetal.code).revision,
  ))

test("Measurement unit preserved", () =>
  assert.equal(makeReading("fetal", fetal).unit, "/min"))

test("Independent twin identities", () => {
  const second = "22222222-2222-4222-8222-222222222222"

  assert.notEqual(
    panel("fetal", baby, [fetal]).fetus_id,
    panel("fetal", second, [fetal]).fetus_id,
  )
})

test("Input draft remains unchanged", () => {
  const original = JSON.stringify(fetal)
  panel("fetal", baby, [fetal])
  assert.equal(JSON.stringify(fetal), original)
})

console.log("\nTotal maternity recording tests:", passed)
console.log("ALL MATERNITY RECORDING TESTS PASSED!")
