-- Cover foreign-key columns that do not have a usable leading index.
-- Existing primary-key and composite indexes are intentionally left untouched.

CREATE INDEX IF NOT EXISTS idx_access_requests_assigned_approver_id ON public.access_requests (assigned_approver_id);
CREATE INDEX IF NOT EXISTS idx_access_requests_decided_by ON public.access_requests (decided_by);
CREATE INDEX IF NOT EXISTS idx_access_requests_requester_id ON public.access_requests (requester_id);
CREATE INDEX IF NOT EXISTS idx_approval_history_approver_id ON public.approval_history (approver_id);
CREATE INDEX IF NOT EXISTS idx_approval_history_request_id ON public.approval_history (request_id);
CREATE INDEX IF NOT EXISTS idx_approval_history_requester_id ON public.approval_history (requester_id);
CREATE INDEX IF NOT EXISTS idx_batches_store_code ON public.batches (store_code);
CREATE INDEX IF NOT EXISTS idx_cash_closes_store_code ON public.cash_closes (store_code);
CREATE INDEX IF NOT EXISTS idx_kpis_store_code ON public.kpis (store_code);
CREATE INDEX IF NOT EXISTS idx_mc_access_request_events_actor_id ON public.mc_access_request_events (actor_id);
CREATE INDEX IF NOT EXISTS idx_mc_access_request_events_request_id ON public.mc_access_request_events (request_id);
CREATE INDEX IF NOT EXISTS idx_mc_access_requests_decided_by ON public.mc_access_requests (decided_by);
CREATE INDEX IF NOT EXISTS idx_mc_access_requests_user_id ON public.mc_access_requests (user_id);
CREATE INDEX IF NOT EXISTS idx_mc_audit_log_actor_id ON public.mc_audit_log (actor_id);
CREATE INDEX IF NOT EXISTS idx_mc_invites_accepted_by ON public.mc_invites (accepted_by);
CREATE INDEX IF NOT EXISTS idx_mc_invites_invited_by ON public.mc_invites (invited_by);
CREATE INDEX IF NOT EXISTS idx_mc_operational_audit_events_actor_id ON public.mc_operational_audit_events (actor_id);
CREATE INDEX IF NOT EXISTS idx_mc_operational_state_updated_by ON public.mc_operational_state (updated_by);
CREATE INDEX IF NOT EXISTS idx_mc_user_store_access_assigned_by ON public.mc_user_store_access (assigned_by);
CREATE INDEX IF NOT EXISTS idx_profiles_primary_store_code ON public.profiles (primary_store_code);
CREATE INDEX IF NOT EXISTS idx_sessions_store_code ON public.sessions (store_code);
CREATE INDEX IF NOT EXISTS idx_user_store_access_granted_by ON public.user_store_access (granted_by);

-- Harden invite-management SECURITY DEFINER routines against caller-controlled schemas.
ALTER FUNCTION public.mc_accept_invite(text, text) SET search_path = '';
ALTER FUNCTION public.mc_admin_cancel_invite(uuid) SET search_path = '';
ALTER FUNCTION public.mc_admin_create_invite(text, text, text) SET search_path = '';
