
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import ts from "typescript";

const sourceText = readFileSync(
  new URL("../src/catalogue.ts", import.meta.url),
  "utf8"
);

const compiled = ts.transpileModule(
  sourceText,
  {
    compilerOptions: {
      target: ts.ScriptTarget.ES2022,
      module: ts.ModuleKind.ESNext,
    },
  }
);

const { loadCatalogue } = await import(
  "data:text/javascript;base64," +
  Buffer.from(compiled.outputText).toString("base64")
);

let passed = 0;

function success(name) {
  passed++;
  console.log("PASS | " + name);
}

function source(n, edit = () => {}) {

  return async path => {

    const query = new URL(
      path,
      "http://localhost/"
    ).searchParams;

    const page = Number(query.get("page"));
    const limit = Number(query.get("limit"));

    const start = (page - 1) * limit;

    const items = Array.from(
      {
        length: Math.min(
          limit,
          n - start
        ),
      },
      (_, i) => ({
        code: "m" + (start + i),
        revision: 1,
        label: "Test",
        category: "Demo",
        kind: "number",
        unit: "g",
      })
    );

    const data = {
      page,
      limit,
      total: n,
      items,
      has_next: page * limit < n,
    };

    if (page === 2) {
      edit(data);
    }

    return data;
  };
}

console.log("=".repeat(60));
console.log("WARDLIGHT AI");
console.log("MEASUREMENT CATALOGUE TESTS");
console.log("=".repeat(60));

for (const n of [
  0,
  100,
  137,
  200,
  201,
  451,
]) {

  const rows = await loadCatalogue(source(n));

  assert.equal(rows.length, n);

  if (n) {
    assert.equal(
      rows.at(-1).code,
      "m" + (n - 1)
    );
  }

  success(n + " measurement definitions");
}

const rows = await loadCatalogue(
  source(101, data =>
    Object.assign(data.items[0], {
      code: "m0",
      revision: 2,
    })
  )
);

assert.equal(rows.length, 100);
assert.equal(rows[0].revision, 2);

success("Latest revision selection");

const invalidCases = [
  [
    "Missing measurement rejected",
    data => data.items.pop(),
  ],
  [
    "Changing catalogue total rejected",
    data => data.total++,
  ],
  [
    "Incorrect page number rejected",
    data => data.page--,
  ],
  [
    "Duplicate measurement rejected",
    data => data.items[0].code = "m0",
  ],
  [
    "Premature final page rejected",
    data => data.has_next = false,
  ],
  [
    "Network interruption rejected",
    () => {
      throw Error("Offline");
    },
  ],
];

for (const [name, edit] of invalidCases) {

  await assert.rejects(
    loadCatalogue(source(201, edit))
  );

  success(name);
}

assert.equal(passed, 13);

console.log("=".repeat(60));
console.log("Total catalogue tests:", passed);
console.log("ALL CATALOGUE TESTS PASSED!");
