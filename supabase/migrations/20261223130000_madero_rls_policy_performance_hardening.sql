-- Preserve the existing authorization rules while avoiding per-row auth context lookups.
-- Also split the admin ALL policy so it does not overlap the dedicated SELECT policy.

drop policy if exists mc_events_select on public.mc_access_request_events;
create policy mc_events_select
on public.mc_access_request_events
for select
to authenticated
using (
  (select public.mc_is_active_admin())
  or exists (
    select 1
    from public.mc_access_requests r
    where r.id = mc_access_request_events.request_id
      and (
        r.user_id = (select auth.uid())
        or public.mc_has_active_store_role(r.store_code, array['gestor', 'go']::text[])
      )
  )
);

drop policy if exists mc_requests_insert_own on public.mc_access_requests;
create policy mc_requests_insert_own
on public.mc_access_requests
for insert
to authenticated
with check (
  user_id = (select auth.uid())
  and lower(email) = (
    select lower(p.email)
    from public.mc_profiles p
    where p.id = (select auth.uid())
  )
  and exists (
    select 1 from public.stores s
    where s.code = mc_access_requests.store_code
  )
);

drop policy if exists mc_requests_select on public.mc_access_requests;
create policy mc_requests_select
on public.mc_access_requests
for select
to authenticated
using (
  user_id = (select auth.uid())
  or (select public.mc_is_active_admin())
  or public.mc_has_active_store_role(store_code, array['gestor', 'go']::text[])
);

drop policy if exists mc_operational_audit_insert on public.mc_operational_audit_events;
create policy mc_operational_audit_insert
on public.mc_operational_audit_events
for insert
to authenticated
with check (
  actor_id = (select auth.uid())
  and (
    (select public.mc_is_active_admin())
    or public.mc_has_active_store_role(
      store_code,
      array['coordenador', 'gerente', 'gestor']::text[]
    )
  )
);

drop policy if exists mc_profiles_select on public.mc_profiles;
create policy mc_profiles_select
on public.mc_profiles
for select
to authenticated
using (
  id = (select auth.uid())
  or (select public.mc_is_active_admin())
);

drop policy if exists mc_access_admin_manage on public.mc_user_store_access;
create policy mc_access_admin_insert
on public.mc_user_store_access
for insert
to authenticated
with check ((select public.mc_is_active_admin()));

create policy mc_access_admin_update
on public.mc_user_store_access
for update
to authenticated
using ((select public.mc_is_active_admin()))
with check ((select public.mc_is_active_admin()));

create policy mc_access_admin_delete
on public.mc_user_store_access
for delete
to authenticated
using ((select public.mc_is_active_admin()));

drop policy if exists mc_access_select on public.mc_user_store_access;
create policy mc_access_select
on public.mc_user_store_access
for select
to authenticated
using (
  user_id = (select auth.uid())
  or (select public.mc_is_active_admin())
);
