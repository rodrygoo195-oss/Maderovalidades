-- Tabelas do esquema legado sem políticas ativas: bloquear também no nível de GRANT.
REVOKE ALL ON TABLE
  public.audit_logs,
  public.batches,
  public.cash_closes,
  public.profiles,
  public.sessions,
  public.user_store_access,
  public.access_requests,
  public.approval_history
FROM anon, authenticated;

-- Garantir que sequências antigas não sejam acessíveis por clientes.
REVOKE ALL ON ALL SEQUENCES IN SCHEMA public FROM anon, authenticated;
