# Madero AI — foundation (0.1)

Madero AI is a separately deployed, private inference service. The Android/PWA client must never receive model credentials. The current milestone implements a conservative OCR foundation for receiving labels; it does not replace the existing app workflow until the service is deployed, connected through an authenticated Supabase Edge Function, and validated against real Madero label photos.

## Current behavior

- Includes pure deterministic operational tools for expiry classification, exact product+lot duplicate checks, inventory count variance, and waste aggregation. These tools operate only on caller-supplied data; they do not query or write Supabase.

- Accepts JPEG, PNG, or WEBP images (maximum 12 MB; maximum 24 MP).
- Uses PaddleOCR 3.8.0 with the Portuguese recognition model.
- Extracts only explicitly labelled expiry/manufacture dates and lot identifiers.
- Rejects invalid, conflicting, or ambiguous dates instead of guessing.
- Always requires a person to confirm the original packaging before saving.
- Never writes to inventory, batches, or operational tables.
- Keeps model initialization lazy and OCR injectable for deterministic tests.

## Local development

```bash
cd madero-ai
python -m venv .venv
. .venv/bin/activate
pip install -r requirements-dev.txt
python -m unittest discover -s tests -v
```

## CPU container

Build with `docker build -t madero-ai:0.1 ./madero-ai` from the repository root. Set `MADERO_AI_API_KEY` as a deployment secret and expose only HTTPS. The Docker image installs PaddlePaddle CPU 3.2.1 and PaddleOCR 3.8.0; first inference may download model weights and needs outbound access and persistent model cache for efficient restarts.

```bash
docker run --rm -p 8080:8080 -e MADERO_AI_API_KEY='replace-with-long-random-secret' madero-ai:0.1
```

## API

- `GET /health`: liveness/configuration status; does not disclose secrets.
- `POST /v1/read-label`: requires `X-Madero-AI-Key`.

Request JSON fields: `image_base64`, optional `enhanced_image_base64`, `mime_type`, and `store_code`.

The response matches the current Madero Control label-reader field contract (`product`, `lot`, `manufacture_date`, `expiry_date`, per-field confidence, and `agents`). Confidence is OCR confidence, not a proven probability of correctness. Date fields are only returned when an explicit label is detected and a single valid date is unambiguous.

## Deterministic operations library

`app/operations.py` provides validated, unit-testable calculations. `app/tool_catalog.py` exposes a strict allowlist of four read-only tools and exact intent identifiers; unknown intents abstain and arbitrary SQL/function names are not accepted. The authenticated integration layer must supply unit-scoped data and enforce permissions before calling these functions. Results are advisory and never mutate inventory, waste, batches, or indicators.

## Test preparation

See [TEST_PLAN.md](./TEST_PLAN.md) for the controlled pilot checklist, image matrix, security scenarios, acceptance criteria, and execution log template. The interface now displays the stock-catalog comparison and expiry classification returned by the API.

## Production gates

Do not connect the Android/PWA client directly to this service. The next integration step is a Supabase Edge Function that validates the caller's JWT and store permission, then proxies the request using server-side secrets. Deploying requires a separately provisioned HTTPS host, `MADERO_AI_API_KEY`, and `MADERO_AI_URL` Supabase secrets.

Before real-world use, create a labelled test set of representative Madero packaging photos (clear, rotated, glare, low light, faded print, multiple dates, different date formats). Measure exact-match accuracy per field and false-positive rate. Do not auto-register lots based on OCR alone. The full Madero AI modules (inventory, waste, analytics, assistant, guardian) remain planned; they are not implemented by this OCR foundation.
