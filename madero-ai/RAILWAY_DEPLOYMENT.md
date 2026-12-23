# Madero AI OCR — Railway deployment

This service is designed to run as a private CPU Docker service. It is separate from Supabase; the Supabase `read-label` Edge Function remains the authenticated gateway.

## Railway service settings

1. Connect the repository `rodrygoo195-oss/Maderovalidades`.
2. Set the service Root Directory to `/madero-ai`.
3. Use the repository's `railway.json` and Dockerfile builder.
4. Generate a strong random value for `MADERO_AI_API_KEY` in Railway's secret Variables UI. Do not commit it or put it in client-side configuration.
5. Deploy and confirm `GET /health` returns HTTP 200.

The Dockerfile listens on the platform-provided `PORT` (default 8080). The health check is configured at `/health`. Start with CPU; only consider GPU after measuring latency and concurrent workload with approved test labels.

## Supabase Edge Function secrets

After the service has a stable HTTPS domain, configure these server-side secrets for the Supabase project:

- `MADERO_AI_URL`: the Railway service's HTTPS origin (no path suffix).
- `MADERO_AI_API_KEY`: exactly the same generated secret as the Railway variable.

Do not put either value in the PWA/Android app, source control, build arguments, logs, or screenshots. Keep JWT verification enabled on `read-label`.

## Verification gates

- `GET /health` returns 200.
- An unauthenticated request to the Supabase proxy is rejected by the gateway.
- An authenticated but unauthorized store user is rejected by the Edge Function.
- An authorized test user can submit a synthetic label image and receive a structured OCR response.
- Real label photos are tested only in an authorized pilot; the UI must require human confirmation and OCR must never write stock/expiry data automatically.

## Operational notes

PaddleOCR downloads model weights on first inference. Allow outbound model-download access during startup/first use and monitor memory, CPU, response time, and restarts. Confirm the actual model cache location before attaching a persistent volume. Do not enable public access to the OCR API except through the authenticated Supabase gateway; the OCR service itself still requires `X-Madero-AI-Key`.
