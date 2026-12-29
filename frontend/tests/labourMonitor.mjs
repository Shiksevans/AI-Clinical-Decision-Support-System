import assert from "node:assert/strict"
import { readFileSync } from "node:fs"
import { Buffer } from "node:buffer"
import ts from "typescript"

const source = readFileSync(
  new URL("../src/labourMonitorUtils.ts", import.meta.url),
  "utf8",
)

const compiled = ts.transpileModule(source, {
  compilerOptions: {
    target: ts.ScriptTarget.ES2022,
    module: ts.ModuleKind.ESNext,
  },
}).outputText

const {
  labourDefinitions,
  labourEntries,
  labourSeries,
  labourScale,
  compareLabour,
  demoLabour,
  latestLabourEntry,
  validLabourWindow,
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

function panel(code, value, index = 1) {
  const definition = labourDefinitions.find(d => d.code === code)

  return {
    panel_id: "panel-" + index,
    simulation_only: true,
    subject_type: definition.subject,
    fetus_id: definition.subject === "fetal" ? "baby-a" : null,
    observed_at: new Date(
      Date.UTC(2026, 11, 29, index)
    ).toISOString(),
    recorded_by: "Demo",
    setting: "Maternity",
    readings: [{
      id: "reading-" + index,
      code,
      revision: 1,
      unit: definition.stored,
      kind: definition.numeric ? "number" : "text",
      number_value: definition.numeric ? value : null,
      text_value: definition.numeric ? null : value,
      missing_reason: value === null ? "Not assessed" : null,
    }],
  }
}

function entries(...items) {
  return labourEntries(items, "baby-a", "Baby A")
}

const dilation = panel("cervical_dilation", 2)
const fetal = panel("fetal_heart_rate", 142, 2)

test("Nine labour definitions", () =>
  assert.equal(labourDefinitions.length, 9))

test("Six maternal definitions", () =>
  assert.equal(
    labourDefinitions.filter(d => d.subject === "maternal").length, 6
  ))

test("Three fetal definitions", () =>
  assert.equal(
    labourDefinitions.filter(d => d.subject === "fetal").length, 3
  ))

test("Unique measurement codes", () =>
  assert.equal(new Set(labourDefinitions.map(d => d.code)).size, 9))

for (const definition of labourDefinitions) {
  test("Measurement / " + definition.code, () => {
    const value = definition.numeric ? 2 : "Synthetic"
    const result = entries(panel(definition.code, value))
    assert.equal(result[0].value, value)
  })
}

test("Independent maternal and fetal records", () =>
  assert.equal(entries(dilation, fetal).length, 2))

test("Wrong twin rejected", () =>
  assert.throws(() =>
    labourEntries([fetal], "baby-b", "Baby B")))

test("Missing fetal selection rejected", () =>
  assert.throws(() =>
    labourEntries([fetal], null, "")))

test("Maternal observation with fetus rejected", () =>
  assert.throws(() =>
    entries({ ...dilation, fetus_id: "baby-a" })))

test("Non-simulation record rejected", () =>
  assert.throws(() =>
    entries({ ...dilation, simulation_only: false })))

test("Duplicate reading rejected", () =>
  assert.throws(() => entries(dilation, dilation)))

test("Zero measurement preserved", () =>
  assert.equal(
    entries(panel("cervical_dilation", 0))[0].value, 0
  ))

test("Missing observation retained", () =>
  assert.equal(
    entries(panel("cervical_dilation", null))[0].value, null
  ))

test("Chronological ordering", () =>
  assert.equal(
    entries(fetal, dilation)[0].definition.code, "cervical_dilation"
  ))

test("Latest measurement", () =>
  assert.equal(
    latestLabourEntry(
      entries(dilation, panel("cervical_dilation", 4, 3)),
      "cervical_dilation",
    ).value,
    4,
  ))

test("Independent chart series", () =>
  assert.equal(
    labourSeries(entries(dilation, fetal), "fetal_heart_rate").length,
    1,
  ))

test("Missing chart gap", () =>
  assert.equal(
    labourSeries(
      entries(panel("cervical_dilation", null)),
      "cervical_dilation",
    )[0].value,
    null,
  ))

test("Incorrect unit rejected", () => {
  const item = panel("cervical_dilation", 2)
  item.readings[0].unit = "kg"
  assert.throws(() => entries(item))
})

test("Incorrect revision rejected", () => {
  const item = panel("cervical_dilation", 2)
  item.readings[0].revision = 999
  assert.throws(() => entries(item))
})

test("Invalid timestamp rejected", () =>
  assert.throws(() =>
    entries({ ...dilation, observed_at: "invalid" })))

test("Missing reason required", () => {
  const item = panel("cervical_dilation", null)
  item.readings[0].missing_reason = null
  assert.throws(() => entries(item))
})

test("Valid date window", () =>
  assert.equal(validLabourWindow("2026-12-25", "2026-12-29"), true))

test("Single date accepted", () =>
  assert.equal(validLabourWindow("2026-12-29", "2026-12-29"), true))

test("Reversed dates rejected", () =>
  assert.equal(validLabourWindow("2026-12-29", "2026-12-25"), false))

test("Invalid date rejected", () =>
  assert.equal(validLabourWindow("2026-02-30", "2026-03-01"), false))

test("Empty history supported", () =>
  assert.equal(entries().length, 0))

test("Fixed dilation axis", () =>
  assert.deepEqual(
    labourScale("cervical_dilation", [0, 10]).domain,
    [0, 10]
  ))

test("Fixed effacement axis", () =>
  assert.deepEqual(
    labourScale("cervical_effacement", [30]).domain,
    [0, 100]
  ))

test("Outside display range remains visible", () =>
  assert.deepEqual(
    labourScale("cervical_dilation", [11]),
    {
      domain: ["auto", "auto"],
      outside: true,
    }
  ))

test("Negative values trigger rescaling", () =>
  assert.equal(
    labourScale("cervical_effacement", [-1]).outside,
    true
  ))

test("Pulse uses automatic scale", () =>
  assert.deepEqual(
    labourScale("maternal_pulse", [82]).domain,
    ["auto", "auto"]
  ))

test("Irregular progression preserves an explicit gap", () => {
  const code = "cervical_dilation"

  const rows = entries(
    panel(code, 6, 7),
    panel(code, 2, 1),
    panel(code, null, 4),
    panel(code, 3, 2),
  )

  const points = labourSeries(rows, code)

  assert.deepEqual(
    points.map(point => point.value),
    [2, 3, null, 6]
  )

  assert.equal(
    points[3].time - points[0].time,
    6 * 3600000
  )
})

const comparisonCode = "cervical_dilation"

const demoA = demoLabour("A")

const changeOf = (...values) =>
  compareLabour(
    entries(
      ...values.map((value, index) =>
        panel(comparisonCode, value, index + 1)
      )
    ),
    comparisonCode
  )

test("Single reading has no comparison", () =>
  assert.equal(changeOf(2), null))

test("Comparison does not bridge missing observation", () =>
  assert.equal(changeOf(1, null, 3), null))

test("Missing latest observation blocks comparison", () =>
  assert.equal(changeOf(2, null), null))

test("Zero remains a valid previous observation", () =>
  assert.equal(changeOf(0, 2).change, 2))

test("Numerical decrease detected", () =>
  assert.equal(changeOf(4, 3).change, -1))

test("Unchanged numerical measurement", () =>
  assert.equal(changeOf(3, 3).change, 0))

test("Seven synthetic observation times", () =>
  assert.equal(
    labourSeries(demoA, comparisonCode).length,
    7
  ))

test("Independent synthetic Baby A heart rate", () =>
  assert.equal(
    labourSeries(
      demoA,
      "fetal_heart_rate"
    ).at(-1).value,
    144
  ))

test("Independent synthetic Baby B heart rate", () =>
  assert.equal(
    labourSeries(
      demoLabour("B"),
      "fetal_heart_rate"
    ).at(-1).value,
    148
  ))

test("Original measurements unchanged", () => {
  const original = JSON.stringify(dilation)
  entries(dilation)
  assert.equal(JSON.stringify(dilation), original)
})

console.log("\nTotal labour monitoring tests:", passed)
console.log("ALL LABOUR MONITORING TESTS PASSED!")
