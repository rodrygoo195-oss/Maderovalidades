-- Open registration with mandatory store-scoped approval.
-- Invitation records are retained for audit/history, but no longer gate signup.

ALTER TABLE public.mc_profiles
  ADD COLUMN IF NOT EXISTS requested_store_code text;

CREATE OR REPLACE FUNCTION public.mc_handle_new_auth_user()
RETURNS trigger
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $$
DECLARE
  v_full_name text := trim(coalesce(NEW.raw_user_meta_data ->> 'full_name', ''));
  v_store_code text := upper(trim(coalesce(NEW.raw_user_meta_data ->> 'store_code', '')));
BEGIN
  IF NEW.email IS NULL OR trim(NEW.email) = '' THEN
    RAISE EXCEPTION 'Informe um e-mail válido para criar sua conta.';
  END IF;

  IF v_full_name = '' THEN
    RAISE EXCEPTION 'Informe seu nome completo para criar sua conta.';
  END IF;

  IF v_store_code = '' OR NOT EXISTS (
    SELECT 1 FROM public.stores s WHERE upper(s.code) = v_store_code
  ) THEN
    RAISE EXCEPTION 'Selecione uma filial válida antes de criar sua conta.';
  END IF;

  INSERT INTO public.mc_profiles (id, email, full_name, status, requested_store_code)
  VALUES (NEW.id, lower(NEW.email), v_full_name, 'pending', v_store_code)
  ON CONFLICT (id) DO UPDATE
    SET email = EXCLUDED.email,
        full_name = EXCLUDED.full_name,
        requested_store_code = COALESCE(public.mc_profiles.requested_store_code, EXCLUDED.requested_store_code);

  RETURN NEW;
END;
$$;

CREATE OR REPLACE FUNCTION public.mc_submit_access_request(
  p_full_name text,
  p_store_code text,
  p_requested_role text
)
RETURNS jsonb
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $$
DECLARE
  v_user_id uuid := auth.uid();
  v_email text;
  v_confirmed_at timestamptz;
  v_profile public.mc_profiles%ROWTYPE;
  v_store_code text := upper(trim(coalesce(p_store_code, '')));
  v_request_id uuid;
BEGIN
  IF v_user_id IS NULL THEN
    RAISE EXCEPTION 'Entre com sua conta para solicitar acesso.';
  END IF;

  IF trim(coalesce(p_full_name, '')) = '' THEN
    RAISE EXCEPTION 'Informe seu nome completo.';
  END IF;

  SELECT lower(u.email), u.email_confirmed_at
    INTO v_email, v_confirmed_at
    FROM auth.users u
   WHERE u.id = v_user_id;

  IF NOT FOUND OR v_confirmed_at IS NULL THEN
    RAISE EXCEPTION 'Confirme seu e-mail antes de solicitar acesso.';
  END IF;

  SELECT *
    INTO v_profile
    FROM public.mc_profiles p
   WHERE p.id = v_user_id
   FOR UPDATE;

  IF NOT FOUND THEN
    RAISE EXCEPTION 'Perfil não encontrado. Procure o ADM.';
  END IF;

  IF v_profile.status = 'blocked' THEN
    RAISE EXCEPTION 'Usuário bloqueado.';
  END IF;

  IF lower(v_profile.email) <> v_email THEN
    RAISE EXCEPTION 'O e-mail do perfil não corresponde ao e-mail autenticado.';
  END IF;

  IF v_store_code = '' OR NOT EXISTS (
    SELECT 1 FROM public.stores s WHERE upper(s.code) = v_store_code
  ) THEN
    RAISE EXCEPTION 'Filial selecionada inválida.';
  END IF;

  IF v_profile.requested_store_code IS NOT NULL
     AND upper(v_profile.requested_store_code) <> v_store_code THEN
    RAISE EXCEPTION 'A filial solicitada não corresponde à filial escolhida no cadastro.';
  END IF;

  UPDATE public.mc_profiles
     SET full_name = trim(p_full_name),
         requested_store_code = v_store_code
   WHERE id = v_user_id;

  IF EXISTS (
    SELECT 1
      FROM public.mc_access_requests r
     WHERE r.user_id = v_user_id
       AND r.store_code = v_store_code
       AND r.status = 'pending'
  ) THEN
    RETURN jsonb_build_object(
      'success', true,
      'status', 'pending',
      'message', 'Sua solicitação já está aguardando aprovação.'
    );
  END IF;

  -- O solicitante nunca escolhe o próprio cargo. A liderança define o cargo ao aprovar.
  INSERT INTO public.mc_access_requests (
    user_id, full_name, email, store_code, requested_role
  ) VALUES (
    v_user_id, trim(p_full_name), v_email, v_store_code, 'coordenador'
  )
  RETURNING id INTO v_request_id;

  INSERT INTO public.mc_access_request_events (request_id, actor_id, action, reason)
  VALUES (v_request_id, v_user_id, 'created', 'Solicitação enviada pelo funcionário após confirmar o e-mail.');

  INSERT INTO public.mc_audit_log (
    actor_id, store_code, action, module, record_id, details
  ) VALUES (
    v_user_id, v_store_code, 'access_request_created', 'access_management', v_request_id::text,
    jsonb_build_object('email', v_email, 'requested_role', 'coordenador')
  );

  RETURN jsonb_build_object(
    'success', true,
    'request_id', v_request_id,
    'status', 'pending',
    'message', 'Solicitação enviada. Aguarde a aprovação da liderança.'
  );
END;
$$;

CREATE OR REPLACE FUNCTION public.mc_decide_access_request_v3(
  p_request_id uuid,
  p_decision text,
  p_approved_role text,
  p_reason text DEFAULT NULL
)
RETURNS jsonb
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $$
BEGIN
  IF p_decision = 'approved' THEN
    IF p_approved_role IS NULL OR p_approved_role NOT IN ('coordenador', 'gerente', 'gestor', 'go') THEN
      RAISE EXCEPTION 'Cargo de aprovação inválido.';
    END IF;

    UPDATE public.mc_access_requests
       SET requested_role = p_approved_role
     WHERE id = p_request_id
       AND status = 'pending';

    IF NOT FOUND THEN
      RAISE EXCEPTION 'Solicitação inexistente ou já decidida.';
    END IF;
  END IF;

  -- Reutiliza as validações de escopo, autoaprovação, auditoria e concessão
  -- já implementadas na função v2. Se a validação falhar, a transação inteira reverte.
  RETURN public.mc_decide_access_request_v2(p_request_id, p_decision, p_reason);
END;
$$;

REVOKE ALL ON FUNCTION public.mc_handle_new_auth_user() FROM PUBLIC, anon, authenticated;
REVOKE ALL ON FUNCTION public.mc_submit_access_request(text, text, text) FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION public.mc_submit_access_request(text, text, text) TO authenticated;

REVOKE ALL ON FUNCTION public.mc_decide_access_request_v3(uuid, text, text, text) FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION public.mc_decide_access_request_v3(uuid, text, text, text) TO authenticated;

-- Prevent clients from bypassing the approval UI/role selection through legacy RPCs.
REVOKE ALL ON FUNCTION public.mc_decide_access_request(uuid, text, text) FROM PUBLIC, anon, authenticated;
REVOKE ALL ON FUNCTION public.mc_decide_access_request_v2(uuid, text, text) FROM PUBLIC, anon, authenticated;
REVOKE ALL ON FUNCTION public.mc_accept_invite(text, text) FROM PUBLIC, anon, authenticated;
REVOKE ALL ON FUNCTION public.mc_admin_create_invite(text, text, text) FROM PUBLIC, anon, authenticated;
REVOKE ALL ON FUNCTION public.mc_admin_cancel_invite(uuid) FROM PUBLIC, anon, authenticated;
