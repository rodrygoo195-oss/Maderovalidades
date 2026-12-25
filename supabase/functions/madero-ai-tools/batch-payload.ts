export type BatchRow = Record<string, unknown>;

/**
 * Supports both legacy array snapshots and the current object snapshot:
 * { batches: [...], products: [...] }.
 */
export function extractBatchRows(payload: unknown): BatchRow[] {
  let rows: unknown;
  if (Array.isArray(payload)) {
    rows = payload;
  } else if (payload !== null && typeof payload === "object") {
    rows = (payload as Record<string, unknown>).batches;
  }
  if (!Array.isArray(rows)) return [];
  return rows.filter(
    (row): row is BatchRow => row !== null && typeof row === "object" && !Array.isArray(row),
  );
}
