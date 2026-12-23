-- Harden the remaining invite-management SECURITY DEFINER routines.
-- Their application objects and auth helpers are schema-qualified; an empty
-- search_path keeps caller-controlled schemas (including pg_temp) out of name resolution.

ALTER FUNCTION public.mc_accept_invite(text, text)
  SET search_path = '';
ALTER FUNCTION public.mc_admin_cancel_invite(uuid)
  SET search_path = '';
ALTER FUNCTION public.mc_admin_create_invite(text, text, text)
  SET search_path = '';
