-- Central operational synchronization for Madero Control.
-- Applied to Supabase project xztmjetehmmdlqbggxtx on 2026-12-22.

create table if not exists public.mc_operational_state (
  store_code text not null references public.stores(code) on update cascade on delete restrict,
  module text not null check (module in ('batches','inventory','movements','cash','kpis')),
  payload jsonb not null default '{}'::jsonb,
  revision bigint not null default 0 check (revision >= 0),
  updated_by uuid references auth.users(id) on delete set null,
  updated_at timestamptz not null default now(),
  primary key (store_code, module)
);

alter table public.mc_operational_state enable row level security;
revoke all on public.mc_operational_state from anon, authenticated;
grant select on public.mc_operational_state to authenticated;

drop policy if exists mc_operational_state_read on public.mc_operational_state;
create policy mc_operational_state_read on public.mc_operational_state
for select to authenticated
using (
  public.mc_is_active_admin()
  or public.mc_has_active_store_role(store_code, array['coordenador','gerente','gestor','go']::text[])
);

create table if not exists public.mc_operational_audit_events (
  id uuid primary key default gen_random_uuid(),
  store_code text not null references public.stores(code) on update cascade on delete restrict,
  actor_id uuid not null references public.mc_profiles(id) on delete restrict,
  actor_name text not null default 'Usuário',
  action text not null,
  detail text not null default '',
  extra text not null default '',
  created_at timestamptz not null default now()
);

create index if not exists mc_operational_audit_events_store_created_idx
  on public.mc_operational_audit_events(store_code, created_at desc);

alter table public.mc_operational_audit_events enable row level security;
revoke all on public.mc_operational_audit_events from anon, authenticated;
grant select, insert on public.mc_operational_audit_events to authenticated;

drop policy if exists mc_operational_audit_read on public.mc_operational_audit_events;
create policy mc_operational_audit_read on public.mc_operational_audit_events
for select to authenticated
using (
  public.mc_is_active_admin()
  or public.mc_has_active_store_role(store_code, array['coordenador','gerente','gestor','go']::text[])
);

drop policy if exists mc_operational_audit_insert on public.mc_operational_audit_events;
create policy mc_operational_audit_insert on public.mc_operational_audit_events
for insert to authenticated
with check (
  actor_id = auth.uid()
  and (
    public.mc_is_active_admin()
    or public.mc_has_active_store_role(store_code, array['coordenador','gerente','gestor']::text[])
  )
);

create or replace function public.mc_save_operational_state(
  p_store_code text,
  p_module text,
  p_payload jsonb,
  p_expected_revision bigint
)
returns jsonb
language plpgsql
security definer
set search_path = ''
as $function$
declare
  v_revision bigint;
  v_roles text[];
begin
  if auth.uid() is null then
    return jsonb_build_object('ok', false, 'message', 'Autenticação necessária.');
  end if;
  if p_store_code is null or length(trim(p_store_code)) = 0
     or p_module not in ('batches','inventory','movements','cash','kpis')
     or p_payload is null
     or jsonb_typeof(p_payload) not in ('array','object') then
    return jsonb_build_object('ok', false, 'message', 'Dados de sincronização inválidos.');
  end if;

  if p_module = 'kpis' then
    v_roles := array['gerente','gestor']::text[];
  else
    v_roles := array['coordenador','gerente','gestor']::text[];
  end if;
  if not public.mc_is_active_admin()
     and not public.mc_has_active_store_role(p_store_code, v_roles) then
    return jsonb_build_object('ok', false, 'message', 'Sem permissão para sincronizar este módulo nesta unidade.');
  end if;

  perform pg_catalog.pg_advisory_xact_lock(pg_catalog.hashtext(p_store_code), pg_catalog.hashtext(p_module));
  select s.revision into v_revision
    from public.mc_operational_state s
   where s.store_code = p_store_code and s.module = p_module
   for update;
  if v_revision is null then v_revision := 0; end if;

  if v_revision <> coalesce(p_expected_revision, 0) then
    return jsonb_build_object('ok', false, 'conflict', true, 'revision', v_revision,
      'message', 'Os dados foram alterados em outro dispositivo. Atualize a versão antes de salvar.');
  end if;

  insert into public.mc_operational_state(store_code, module, payload, revision, updated_by, updated_at)
  values (p_store_code, p_module, p_payload, v_revision + 1, auth.uid(), now())
  on conflict (store_code, module) do update
    set payload = excluded.payload, revision = excluded.revision,
        updated_by = excluded.updated_by, updated_at = excluded.updated_at;
  return jsonb_build_object('ok', true, 'revision', v_revision + 1);
end;
$function$;

revoke all on function public.mc_save_operational_state(text,text,jsonb,bigint) from public, anon;
grant execute on function public.mc_save_operational_state(text,text,jsonb,bigint) to authenticated;

do $publication$
begin
  if exists (select 1 from pg_catalog.pg_publication where pubname = 'supabase_realtime') then
    begin
      alter publication supabase_realtime add table public.mc_operational_state;
    exception when duplicate_object then null;
    end;
    begin
      alter publication supabase_realtime add table public.mc_operational_audit_events;
    exception when duplicate_object then null;
    end;
  end if;
end;
$publication$;
