
import assert from "node:assert/strict"
import { readFileSync } from "node:fs"
import ts from "typescript"

const source = readFileSync(
  new URL("../src/maternityDates.ts", import.meta.url),
  "utf8"
)

const compiled = ts.transpileModule(source, {
  compilerOptions: {
    target: ts.ScriptTarget.ES2022,
    module: ts.ModuleKind.ESNext,
  },
})

const {
  readableDate,
  dateNumber,
  dayDifference,
  reviewMaternityDates,
} = await import(
  "data:text/javascript;base64," +
  Buffer.from(compiled.outputText).toString("base64")
)

let passed = 0

function test(name, fn) {
  fn()
  passed++
  console.log("PASS | " + name)
}

const today = "2026-12-29"

const normal = {
  lastMenstrualPeriod: "2026-06-01",
  estimatedDueDate: "2027-03-08",
  referenceDate: "2026-09-07",
  referenceDays: 98,
  fetuses: [
    {
      label: "Baby A",
      identifiedOn: "2026-09-07",
    },
    {
      label: "Baby B",
      identifiedOn: "2026-09-07",
    },
  ],
}

const review = (input) =>
  reviewMaternityDates(input, today)

console.log("WARDLIGHT AI - MATERNITY DATE TESTS")

test("Readable June date", () => {
  assert.equal(readableDate("2026-06-01"), "1 June 2026")
})

test("Readable September date", () => {
  assert.equal(readableDate("2026-09-07"), "7 September 2026")
})

test("Readable estimated due date", () => {
  assert.equal(readableDate("2027-03-08"), "8 March 2027")
})

test("Reversed month remains distinguishable", () => {
  assert.equal(readableDate("2027-08-03"), "3 August 2027")
})

test("Valid leap year", () => {
  assert.equal(readableDate("2024-02-29"), "29 February 2024")
})

test("Invalid leap year rejected", () => {
  assert.equal(dateNumber("2025-02-29"), null)
})

test("Invalid month rejected", () => {
  assert.equal(dateNumber("2026-13-01"), null)
})

test("Invalid day rejected", () => {
  assert.equal(dateNumber("2026-04-31"), null)
})

test("Ambiguous date string rejected", () => {
  assert.equal(dateNumber("09/07/2026"), null)
})

test("Missing date displayed", () => {
  assert.equal(readableDate(null), "Not recorded")
})

test("Correct reference difference", () => {
  assert.equal(
    dayDifference("2026-06-01", "2026-09-07"),
    98
  )
})

test("Historical evaluation difference", () => {
  assert.equal(
    dayDifference("2026-09-07", "2026-12-29"),
    113
  )
})

test("Year boundary", () => {
  assert.equal(
    dayDifference("2026-12-31", "2027-01-01"),
    1
  )
})

test("Leap year boundary", () => {
  assert.equal(
    dayDifference("2024-02-28", "2024-03-01"),
    2
  )
})

test("Valid twin registration", () => {
  const r = review(normal)
  assert.equal(r.errors.length, 0)
  assert.equal(r.warnings.length, 0)
})

test("Separate twin identification previews", () => {
  const r = review(normal)
  assert.ok(r.entries.some(x => x.includes("Baby A")))
  assert.ok(r.entries.some(x => x.includes("Baby B")))
})

test("Reversed demonstration dates detected", () => {
  const r = review({
    ...normal,
    lastMenstrualPeriod: "2026-01-06",
    referenceDate: "2026-07-09",
    estimatedDueDate: "2027-08-03",
  })
  assert.ok(r.warnings.length > 0)
})

test("Future menstrual period rejected", () => {
  assert.ok(review({
    lastMenstrualPeriod: "2027-01-01",
  }).errors.length > 0)
})

test("Future due date accepted", () => {
  assert.equal(review({
    estimatedDueDate: "2027-03-08",
  }).errors.length, 0)
})

test("Due date before LMP rejected", () => {
  assert.ok(review({
    lastMenstrualPeriod: "2026-06-01",
    estimatedDueDate: "2026-05-01",
  }).errors.length > 0)
})

test("Reference before LMP rejected", () => {
  assert.ok(review({
    ...normal,
    referenceDate: "2026-05-20",
  }).errors.length > 0)
})

test("Missing reference days rejected", () => {
  assert.ok(review({
    referenceDate: "2026-09-07",
  }).errors.length > 0)
})

test("Missing reference date rejected", () => {
  assert.ok(review({
    referenceDays: 98,
  }).errors.length > 0)
})

test("Zero reference days preserved", () => {
  assert.equal(review({
    referenceDate: "2026-09-07",
    referenceDays: 0,
  }).errors.length, 0)
})

test("Negative reference days rejected", () => {
  assert.ok(review({
    referenceDate: "2026-09-07",
    referenceDays: -1,
  }).errors.length > 0)
})

test("Future fetal identification rejected", () => {
  assert.ok(review({
    fetuses: [{
      label: "Baby A",
      identifiedOn: "2027-01-01",
    }],
  }).errors.length > 0)
})

test("Early fetal identification warning", () => {
  assert.ok(review({
    ...normal,
    fetuses: [{
      label: "Baby A",
      identifiedOn: "2026-05-01",
    }],
  }).warnings.length > 0)
})

test("Pregnancy end before LMP rejected", () => {
  assert.ok(review({
    ...normal,
    endDate: "2026-04-01",
  }).errors.length > 0)
})

test("Empty optional dates accepted", () => {
  assert.equal(review({}).errors.length, 0)
})

test("Date review does not modify input", () => {
  const copy = JSON.stringify(normal)
  review(normal)
  assert.equal(JSON.stringify(normal), copy)
})

assert.equal(passed, 30)

console.log("\nTotal maternity date tests:", passed)
console.log("ALL MATERNITY DATE TESTS PASSED!")
