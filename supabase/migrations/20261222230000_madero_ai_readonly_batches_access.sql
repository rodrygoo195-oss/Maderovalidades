-- Read-only access to batch data for the authenticated Madero AI tools.
-- RLS remains the authorization boundary: users can read only batches belonging
-- to a store where they have an active operational role. No write grants added.

GRANT SELECT ON TABLE public.batches TO authenticated;

CREATE POLICY batches_authorized_store_read
ON public.batches
FOR SELECT
TO authenticated
USING (
  public.mc_is_active_admin()
  OR public.mc_has_active_store_role(
    store_code,
    ARRAY['coordenador', 'gerente', 'gestor', 'go']::text[]
  )
);
