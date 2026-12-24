ALTER TABLE public.kpis ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS kpis_authorized_store_read ON public.kpis;
DROP POLICY IF EXISTS kpis_admin_insert ON public.kpis;
DROP POLICY IF EXISTS kpis_admin_update ON public.kpis;
DROP POLICY IF EXISTS kpis_admin_delete ON public.kpis;

CREATE POLICY kpis_authorized_store_read
ON public.kpis FOR SELECT
TO authenticated
USING (
  public.mc_is_active_admin()
  OR public.mc_has_active_store_role(
    store_code,
    ARRAY['coordenador','gerente','gestor','go']::text[]
  )
);

CREATE POLICY kpis_admin_insert
ON public.kpis FOR INSERT
TO authenticated
WITH CHECK (public.mc_is_active_admin());

CREATE POLICY kpis_admin_update
ON public.kpis FOR UPDATE
TO authenticated
USING (public.mc_is_active_admin())
WITH CHECK (public.mc_is_active_admin());

CREATE POLICY kpis_admin_delete
ON public.kpis FOR DELETE
TO authenticated
USING (public.mc_is_active_admin());

REVOKE ALL ON TABLE public.kpis FROM anon, authenticated;
GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE public.kpis TO authenticated;
