# Madero AI tools — Supabase Edge Function

Deployed function: `madero-ai-tools` (`verify_jwt = true`).

Allowed intents:
- `expiry.classify`
- `inventory.find_duplicate` (queries only batches in the caller's authorized store)
- `inventory.compare_count`
- `waste.summarize` (currently summarizes caller-supplied records; it does not read a waste table)

All tools are read-only. Unknown intents are rejected. The function authenticates the Supabase user and validates active store access through `mc_has_active_store_role` or active-admin status. `batches` read access is granted only to `authenticated` and constrained by RLS to active roles for the row's store. No service-role key is used and no operational data is written.
