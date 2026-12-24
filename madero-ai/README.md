# Madero AI — foundation (0.1)

Madero AI is a separately deployed private inference service plus a Supabase-hosted, authenticated operational tools gateway. The OCR service runs on Railway and is reached only through the authenticated Supabase `read-label` proxy. The Android/PWA client never receives model credentials; real-label use remains subject to an authorized pilot and human confirmation.

## Current behavior

- Supabase Edge Function `madero-ai-tools` is deployed with JWT verification enabled.
- The gateway exposes four exact, allowlisted read-only intents: expiry classification, duplicate lookup, inventory count comparison, and waste aggregation.
- Duplicate lookup reads only `public.batches` rows for the authenticated user's authorized store; RLS enforces the same store scope.
- `waste.summarize` reads the authenticated unit's canonical `mc_operational_state` `movements` snapshot under RLS and aggregates only `DESCARTE` records; it never accepts caller-invented totals.
- No tool writes or changes operational data. Unknown intents and invalid parameters are rejected.
- The OCR service is hosted separately on Railway with PaddleOCR 3.8.0; the Supabase `read-label` proxy remains the authenticated gateway.
- PaddleOCR is preloaded at service startup by default (`MADERO_AI_PRELOAD_OCR=false` disables this); clear enhanced images use one OCR pass and the original image is analyzed only as a fallback when product/expiry data is missing or uncertain.

## Invoke the Supabase tools gateway

Call `POST https://xztmjetehmmdlqbggxtx.supabase.co/functions/v1/madero-ai-tools` with a signed-in user's Supabase JWT in the `Authorization: Bearer <user-jwt>` header and JSON body.

Example expiry request:

```json
{
  "store_code": "UNIT_CODE",
  "intent": "expiry.classify",
  "expiry_date": "2026-12-29"
}
```

Allowed intents and required inputs:
- `expiry.classify`: `expiry_date` (ISO YYYY-MM-DD), optional `as_of`.
- `inventory.find_duplicate`: `product`, `lot`; searches the authorized unit's batches (up to 1,500 rows and reports whether the search was complete).
- `inventory.compare_count`: non-negative numeric `expected`, `counted`.
- `waste.summarize`: no client-supplied records; reads and aggregates synchronized movements from the authenticated unit.

Every request also requires `store_code` and an active authorized role (or active admin). JWT verification is enabled at the Edge Function platform layer and user identity is checked again inside the handler.

## Deterministic operations library and OCR

`app/operations.py` provides validated, unit-testable calculations. `app/tool_catalog.py` exposes the same strict allowlist of four read-only tools. The Supabase gateway is implemented in `supabase/functions/madero-ai-tools/index.ts`; its batch lookup uses RLS, never a service-role key.

The separate OCR API `POST /v1/read-label` still requires `X-Madero-AI-Key`. It accepts JPEG, PNG, or WEBP images (maximum 12 MB; maximum 24 MP), uses PaddleOCR 3.8.0, rejects ambiguous dates, and requires human confirmation. Its existing `read-label` Supabase proxy still requires the OCR host and secrets `MADERO_AI_URL` and `MADERO_AI_API_KEY`.

## Local development

```bash
cd madero-ai
python -m venv .venv
. .venv/bin/activate
pip install -r requirements-dev.txt
python -m unittest discover -s tests -v
```

## CPU container

Build with `docker build -t madero-ai:0.1 ./madero-ai` from the repository root. Set `MADERO_AI_API_KEY` as a deployment secret and expose only HTTPS. First inference may download model weights and needs outbound access and persistent model cache for efficient restarts.

## Remaining production gates

- [x] Connect the app UI to `madero-ai-tools` using the signed-in user's session (Madero AI tab; four read-only operations).
- Add automated authenticated/unauthenticated and cross-unit integration tests with real test accounts.
- [x] Connect waste aggregation to the approved synchronized `mc_operational_state.movements` snapshot under the user's JWT and RLS.
- Host the separate OCR service, configure its secrets, and deploy/verify the existing `read-label` proxy.
- Validate OCR with real authorized Madero label photos and human review.

No paid API, service-role key, or operational write path is used by the new gateway.
