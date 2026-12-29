export type Def = {
  ward_recordable?: boolean;
  code:string;
  label:string;
  category:string;
  kind:string;
  unit:string;
  revision:number;
}

export async function loadCatalogue(
  get: (path: string) => Promise<{
    page: number;
    limit: number;
    total: number;
    has_next: boolean;
    items: Def[];
  }>
) {
  const size = 100;

  const seen = new Set<string>();

  const latest = new Map<string, Def>();

  let total = -1;

  for (let page = 1; ; page++) {

    const d = await get(
      "measurements/?limit=" + size + "&page=" + page
    );

    if (page === 1) {
      total = d.total;
    }

    const count = Math.min(
      size,
      total - seen.size
    );

    if (
      !Number.isSafeInteger(total) ||
      total < 0 ||
      d.total !== total ||
      d.page !== page ||
      d.limit !== size ||
      !Array.isArray(d.items) ||
      d.items.length !== count ||
      d.has_next !== (page * size < total)
    ) {
      throw Error("Inconsistent catalogue page");
    }

    for (const row of d.items) {

      const key = JSON.stringify([
        row.code,
        row.revision,
      ]);

      if (
        ![
          row.code,
          row.label,
          row.unit,
          row.category,
        ].every(
          x => typeof x === "string" && x.trim()
        ) ||
        !["number", "text"].includes(row.kind) ||
        !Number.isSafeInteger(row.revision) ||
        row.revision < 1 ||
        seen.has(key)
      ) {
        throw Error(
          "Invalid or repeated measurement"
        );
      }

      seen.add(key);

      const prior = latest.get(row.code);

      if (
        !prior ||
        prior.revision < row.revision
      ) {
        latest.set(row.code, row);
      }
    }

    if (!d.has_next) {
      return [...latest.values()];
    }
  }
}
