DROP POLICY IF EXISTS mc_operational_audit_insert ON public.mc_operational_audit_events;
CREATE POLICY mc_operational_audit_insert
ON public.mc_operational_audit_events
FOR INSERT
TO authenticated
WITH CHECK (
  actor_id = (SELECT auth.uid())
  AND (
    (SELECT public.mc_is_active_admin())
    OR public.mc_has_active_store_role(
      store_code,
      ARRAY['coordenador','gerente','gestor','go']::text[]
    )
  )
);
