-- Defense in depth for all access-request inserts, including direct Data API writes.
-- A request is always created for the authenticated, email-confirmed user and starts pending
-- with the least-privileged requested role. The approving leader chooses the final role.
CREATE OR REPLACE FUNCTION public.mc_enforce_access_request_insert()
RETURNS trigger
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $$
DECLARE
  v_user_id uuid := auth.uid();
  v_email text;
  v_confirmed_at timestamptz;
  v_profile_email text;
  v_profile_name text;
  v_profile_store text;
  v_profile_status text;
  v_store_code text := upper(trim(coalesce(NEW.store_code, '')));
BEGIN
  IF v_user_id IS NULL OR NEW.user_id IS DISTINCT FROM v_user_id THEN
    RAISE EXCEPTION 'A solicitação deve pertencer à conta autenticada.';
  END IF;

  SELECT lower(u.email), u.email_confirmed_at
    INTO v_email, v_confirmed_at
    FROM auth.users u
   WHERE u.id = v_user_id;

  IF NOT FOUND OR v_confirmed_at IS NULL THEN
    RAISE EXCEPTION 'Confirme seu e-mail antes de solicitar acesso.';
  END IF;

  SELECT lower(p.email), p.full_name, p.requested_store_code, p.status
    INTO v_profile_email, v_profile_name, v_profile_store, v_profile_status
    FROM public.mc_profiles p
   WHERE p.id = v_user_id
   FOR UPDATE;

  IF NOT FOUND OR v_profile_status = 'blocked' THEN
    RAISE EXCEPTION 'Perfil inexistente ou bloqueado.';
  END IF;

  IF v_profile_email <> v_email THEN
    RAISE EXCEPTION 'O e-mail do perfil não corresponde à conta autenticada.';
  END IF;

  IF trim(coalesce(v_profile_name, '')) = '' THEN
    RAISE EXCEPTION 'Informe seu nome completo no cadastro.';
  END IF;

  IF v_store_code = '' OR NOT EXISTS (
    SELECT 1 FROM public.stores s WHERE upper(s.code) = v_store_code
  ) THEN
    RAISE EXCEPTION 'Selecione uma filial válida.';
  END IF;

  IF v_profile_store IS NOT NULL AND upper(v_profile_store) <> v_store_code THEN
    RAISE EXCEPTION 'A filial solicitada não corresponde à filial escolhida no cadastro.';
  END IF;

  IF v_profile_store IS NULL THEN
    UPDATE public.mc_profiles
       SET requested_store_code = v_store_code
     WHERE id = v_user_id;
  END IF;

  NEW.user_id := v_user_id;
  NEW.full_name := trim(v_profile_name);
  NEW.email := v_email;
  NEW.store_code := v_store_code;
  NEW.requested_role := 'coordenador';
  NEW.status := 'pending';
  NEW.decided_by := NULL;
  NEW.decision_reason := NULL;
  NEW.decided_at := NULL;

  RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS mc_enforce_access_request_insert ON public.mc_access_requests;
CREATE TRIGGER mc_enforce_access_request_insert
BEFORE INSERT ON public.mc_access_requests
FOR EACH ROW
EXECUTE FUNCTION public.mc_enforce_access_request_insert();

REVOKE ALL ON FUNCTION public.mc_enforce_access_request_insert() FROM PUBLIC, anon, authenticated;