-- Preserve invitation history as read-only. New access uses signup + branch approval.
-- Keep old invitation rows as audit history, but remove all client-side write paths.
REVOKE ALL ON TABLE public.mc_invites FROM PUBLIC, anon, authenticated;
GRANT SELECT ON TABLE public.mc_invites TO authenticated;

-- Retire the legacy invitation RPCs for every API role.
REVOKE ALL ON FUNCTION public.mc_accept_invite(text, text) FROM PUBLIC, anon, authenticated, service_role;
REVOKE ALL ON FUNCTION public.mc_admin_create_invite(text, text, text) FROM PUBLIC, anon, authenticated, service_role;
REVOKE ALL ON FUNCTION public.mc_admin_cancel_invite(uuid) FROM PUBLIC, anon, authenticated, service_role;

-- The v2 approval endpoint is internal to the guarded v3 wrapper.
REVOKE ALL ON FUNCTION public.mc_decide_access_request(uuid, text, text) FROM service_role;
REVOKE ALL ON FUNCTION public.mc_decide_access_request_v2(uuid, text, text) FROM service_role;