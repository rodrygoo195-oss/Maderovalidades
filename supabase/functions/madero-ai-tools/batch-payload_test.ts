import { extractBatchRows } from "./batch-payload.ts";

Deno.test("extracts rows from legacy array snapshots", () => {
  const rows = extractBatchRows([{ prod: "Produto A" }, { prod: "Produto B" }]);
  if (rows.length !== 2 || rows[0].prod !== "Produto A") {
    throw new Error("Legacy array snapshot was not preserved.");
  }
});

Deno.test("extracts rows from current object snapshots", () => {
  const rows = extractBatchRows({
    batches: [{ prod: "Produto A", store: "0223" }],
    products: [],
  });
  if (rows.length !== 1 || rows[0].store !== "0223") {
    throw new Error("Nested batches snapshot was not read.");
  }
});

Deno.test("returns no rows for malformed snapshots", () => {
  for (const payload of [null, "invalid", {}, { batches: "invalid" }, [{ prod: "ok" }, null, []]]) {
    const rows = extractBatchRows(payload);
    if (rows.length !== (Array.isArray(payload) ? 1 : 0)) {
      throw new Error("Malformed snapshot handling is incorrect.");
    }
  }
});
