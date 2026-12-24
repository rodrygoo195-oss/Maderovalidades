-- Madero Control: hardening de acesso e catálogo de lojas
-- O catálogo é público apenas como metadado de seleção; alterações ficam restritas ao ADM ativo.

DROP POLICY IF EXISTS stores_catalog_read ON public.stores;
DROP POLICY IF EXISTS stores_admin_insert ON public.stores;
DROP POLICY IF EXISTS stores_admin_update ON public.stores;

CREATE POLICY stores_catalog_read
ON public.stores FOR SELECT
TO anon, authenticated
USING (true);

CREATE POLICY stores_admin_insert
ON public.stores FOR INSERT
TO authenticated
WITH CHECK (public.mc_is_active_admin());

CREATE POLICY stores_admin_update
ON public.stores FOR UPDATE
TO authenticated
USING (public.mc_is_active_admin())
WITH CHECK (public.mc_is_active_admin());

REVOKE ALL ON TABLE public.stores FROM anon, authenticated;
GRANT SELECT ON TABLE public.stores TO anon, authenticated;
GRANT INSERT, UPDATE ON TABLE public.stores TO authenticated;

-- Acesso mínimo às tabelas de gestão de identidade e permissões.
REVOKE ALL ON TABLE
  public.mc_profiles,
  public.mc_user_store_access,
  public.mc_access_requests,
  public.mc_access_request_events,
  public.mc_audit_log,
  public.mc_invites
FROM anon, authenticated;

GRANT SELECT ON TABLE
  public.mc_profiles,
  public.mc_user_store_access,
  public.mc_access_requests,
  public.mc_access_request_events,
  public.mc_audit_log,
  public.mc_invites
TO authenticated;

GRANT INSERT ON TABLE public.mc_access_requests TO authenticated;

-- RPCs explicitamente permitidas. A autorização de cada operação continua validada no servidor.
REVOKE ALL ON FUNCTION public.mc_is_active_admin() FROM PUBLIC, anon, authenticated;
REVOKE ALL ON FUNCTION public.mc_has_active_store_role(text, text[]) FROM PUBLIC, anon, authenticated;
REVOKE ALL ON FUNCTION public.mc_admin_create_invite(text, text, text) FROM PUBLIC, anon, authenticated;
REVOKE ALL ON FUNCTION public.mc_admin_cancel_invite(uuid) FROM PUBLIC, anon, authenticated;
REVOKE ALL ON FUNCTION public.mc_accept_invite(text, text) FROM PUBLIC, anon, authenticated;
REVOKE ALL ON FUNCTION public.mc_submit_access_request(text, text, text) FROM PUBLIC, anon, authenticated;
REVOKE ALL ON FUNCTION public.mc_decide_access_request_v2(uuid, text, text) FROM PUBLIC, anon, authenticated;

GRANT EXECUTE ON FUNCTION public.mc_is_active_admin() TO authenticated;
GRANT EXECUTE ON FUNCTION public.mc_has_active_store_role(text, text[]) TO authenticated;
GRANT EXECUTE ON FUNCTION public.mc_admin_create_invite(text, text, text) TO authenticated;
GRANT EXECUTE ON FUNCTION public.mc_admin_cancel_invite(uuid) TO authenticated;
GRANT EXECUTE ON FUNCTION public.mc_accept_invite(text, text) TO authenticated;
GRANT EXECUTE ON FUNCTION public.mc_submit_access_request(text, text, text) TO authenticated;
GRANT EXECUTE ON FUNCTION public.mc_decide_access_request_v2(uuid, text, text) TO authenticated;

-- Funções antigas/de infraestrutura não são endpoints RPC do cliente.
REVOKE ALL ON FUNCTION public.mc_decide_access_request(uuid, text, text) FROM PUBLIC, anon, authenticated;
REVOKE ALL ON FUNCTION public.mc_handle_new_auth_user() FROM PUBLIC, anon, authenticated;
REVOKE ALL ON FUNCTION public.mc_set_updated_at() FROM PUBLIC, anon, authenticated;
REVOKE ALL ON FUNCTION public.rls_auto_enable() FROM PUBLIC, anon, authenticated;

-- Auditoria de inclusão/alteração do catálogo de lojas.
CREATE OR REPLACE FUNCTION public.mc_audit_store_changes()
RETURNS trigger
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $function$
DECLARE
  v_actor uuid := auth.uid();
  v_action text;
  v_store_code text;
BEGIN
  IF TG_OP = 'INSERT' THEN
    v_action := 'store_created';
    v_store_code := NEW.code;
  ELSE
    v_action := 'store_updated';
    v_store_code := NEW.code;
  END IF;

  INSERT INTO public.mc_audit_log
    (actor_id, store_code, action, module, record_id, details)
  VALUES
    (v_actor, v_store_code, v_action, 'store_management', v_store_code,
     pg_catalog.jsonb_build_object(
       'store_name', NEW.name,
       'operation', TG_OP
     ));

  RETURN NEW;
END;
$function$;

REVOKE ALL ON FUNCTION public.mc_audit_store_changes() FROM PUBLIC, anon, authenticated;

DROP TRIGGER IF EXISTS mc_audit_store_changes_trigger ON public.stores;
CREATE TRIGGER mc_audit_store_changes_trigger
AFTER INSERT OR UPDATE ON public.stores
FOR EACH ROW EXECUTE FUNCTION public.mc_audit_store_changes();

-- Novos objetos no schema exposto não recebem permissões automaticamente.
ALTER DEFAULT PRIVILEGES FOR ROLE postgres IN SCHEMA public
  REVOKE ALL ON TABLES FROM anon, authenticated;
ALTER DEFAULT PRIVILEGES FOR ROLE postgres IN SCHEMA public
  REVOKE EXECUTE ON FUNCTIONS FROM PUBLIC, anon, authenticated;
ALTER DEFAULT PRIVILEGES FOR ROLE postgres IN SCHEMA public
  REVOKE ALL ON SEQUENCES FROM anon, authenticated;
