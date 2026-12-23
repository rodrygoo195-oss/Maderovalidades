-- Enforce invitation-only account creation and access requests.
CREATE OR REPLACE FUNCTION public.mc_handle_new_auth_user()
RETURNS trigger
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path TO ''
AS $function$
BEGIN
  IF NEW.email IS NULL OR NOT EXISTS (
    SELECT 1
    FROM public.mc_invites i
    WHERE lower(i.email) = lower(NEW.email)
      AND i.status = 'pending'
      AND i.expires_at > now()
  ) THEN
    RAISE EXCEPTION 'Cadastro fechado: solicite um convite válido ao administrador.';
  END IF;

  INSERT INTO public.mc_profiles (id, email, full_name, status)
  VALUES (
    NEW.id,
    LOWER(NEW.email),
    COALESCE(NEW.raw_user_meta_data ->> 'full_name', ''),
    'pending'
  )
  ON CONFLICT (id) DO NOTHING;

  RETURN NEW;
END;
$function$;

CREATE OR REPLACE FUNCTION public.mc_validate_invite(p_email text, p_code text)
RETURNS jsonb
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path TO ''
AS $function$
DECLARE
  v_email text := lower(trim(coalesce(p_email, '')));
  v_code text := upper(regexp_replace(trim(coalesce(p_code, '')), '[^A-Fa-f0-9]', '', 'g'));
BEGIN
  IF v_email = '' OR length(v_code) <> 32 THEN
    RETURN jsonb_build_object('success', false, 'message', 'E-mail ou código de convite inválido.');
  END IF;

  IF EXISTS (
    SELECT 1
    FROM public.mc_invites i
    WHERE lower(i.email) = v_email
      AND i.code_hash = md5(v_code)
      AND i.status = 'pending'
      AND i.expires_at > now()
  ) THEN
    RETURN jsonb_build_object('success', true, 'message', 'Convite válido para este e-mail.');
  END IF;

  RETURN jsonb_build_object('success', false, 'message', 'Convite inválido, vencido, cancelado ou emitido para outro e-mail.');
END;
$function$;

REVOKE ALL ON FUNCTION public.mc_validate_invite(text, text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION public.mc_validate_invite(text, text) TO anon, authenticated;

-- Access requests must only be created through mc_accept_invite, which checks
-- the one-time code, invited email, role, store and expiration before calling it.
REVOKE ALL ON FUNCTION public.mc_submit_access_request(text, text, text) FROM PUBLIC, anon, authenticated;
