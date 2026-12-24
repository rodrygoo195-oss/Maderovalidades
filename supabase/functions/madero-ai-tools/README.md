# Madero AI tools — Supabase Edge Function

Deployed function: `madero-ai-tools` (`verify_jwt = true`).

## Allowed intents

- `expiry.classify`: classifies a validity date using the São Paulo calendar date by default.
- `inventory.find_duplicate`: searches the `batches` array stored in the caller-authorized unit's `mc_operational_state` snapshot. It does not query the retired `public.batches` table. The scan checks at most 5,000 unit rows and returns at most 20 matches; `search_complete` indicates whether the scan covered the full snapshot.
- `inventory.compare_count`: calculates the difference and percentage between expected and counted quantities.
- `waste.summarize`: reads the caller-authorized unit's `mc_operational_state` row for module `movements`, then summarizes records with `type = "DESCARTE"` and the matching `store`. It does not accept caller-supplied movement records and does not query a separate waste table. Histories above 5,000 movements are rejected.

## Security

- The function requires a bearer token, validates it with Supabase Auth, and checks active administrator status or an active role in the requested store.
- Database reads use the caller's JWT. Row-level security on `mc_operational_state` remains the database authorization boundary.
- No service-role key is used.
- Request bodies are limited to 16 KB.
- Product and lot search inputs are length-limited and rejected if normalization produces an empty value.
- Waste quantity and value must be finite, non-negative JSON numbers; implicit coercion of null, empty strings, and numeric strings is rejected.
- All intents are read-only. Unknown intents are rejected and no operational data is written.

The legacy `public.batches` table is not used by this Edge Function. Its access is controlled separately by database grants and RLS.
