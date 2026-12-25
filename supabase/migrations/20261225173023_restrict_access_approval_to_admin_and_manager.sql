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
DECLARE
  v_store_code text;
BEGIN
  SELECT r.store_code
    INTO v_store_code
    FROM public.mc_access_requests r
   WHERE r.id = p_request_id
     AND r.status = 'pending';

  IF NOT FOUND THEN
    RAISE EXCEPTION 'Solicitação inexistente ou já decidida.';
  END IF;

  -- G.O. é consulta e auditoria: não pode aprovar/rejeitar nem conceder cargos.
  -- Apenas ADM ativo ou GESTOR ativo da unidade pode decidir solicitações.
  IF NOT public.mc_is_active_admin()
     AND NOT public.mc_has_active_store_role(v_store_code, ARRAY['gestor']::text[]) THEN
    RAISE EXCEPTION 'Somente ADM ou gestor ativo pode decidir solicitações de acesso.';
  END IF;

  IF p_decision = 'approved' THEN
    IF p_approved_role IS NULL
       OR p_approved_role NOT IN ('coordenador', 'gerente', 'gestor', 'go') THEN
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

  -- Reutiliza as validações de escopo, autoaprovação e auditoria.
  RETURN public.mc_decide_access_request_v2(p_request_id, p_decision, p_reason);
END;
$$;

REVOKE ALL ON FUNCTION public.mc_decide_access_request_v3(uuid, text, text, text) FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION public.mc_decide_access_request_v3(uuid, text, text, text) TO authenticated;
