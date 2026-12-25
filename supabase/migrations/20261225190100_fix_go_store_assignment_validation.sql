-- Reapply the assignment function with explicit unnest column aliases for validation.
create or replace function public.mc_set_go_store_assignments(
  p_user_id uuid,
  p_store_codes text[]
)
returns jsonb
language plpgsql
security definer
set search_path = public, pg_temp
as $$
declare
  v_count integer;
begin
  if auth.uid() is null or not public.mc_is_active_admin() then
    raise exception 'Apenas o ADM ativo pode configurar lojas do G.O.';
  end if;
  if p_user_id is null or p_store_codes is null then
    raise exception 'Informe o usuário e as lojas.';
  end if;
  select count(distinct trim(u.code))
    into v_count
    from unnest(p_store_codes) as u(code)
   where trim(u.code) <> '';
  if v_count < 1 or v_count > 10 or v_count <> cardinality(p_store_codes) then
    raise exception 'Selecione de 1 a 10 lojas diferentes.';
  end if;
  if not exists (
    select 1 from public.mc_profiles p
     where p.id = p_user_id and p.status = 'active' and p.is_admin = false
  ) or not exists (
    select 1 from public.mc_user_store_access a
     where a.user_id = p_user_id and a.role = 'go'
  ) then
    raise exception 'O usuário selecionado não é uma conta G.O. ativa.';
  end if;
  if exists (
    select 1 from unnest(p_store_codes) as selected(code)
     where not exists (select 1 from public.stores s where s.code = trim(selected.code))
  ) then
    raise exception 'Uma ou mais lojas selecionadas não existem no cadastro oficial.';
  end if;
  update public.mc_user_store_access
     set active = false
   where user_id = p_user_id and role = 'go'
     and not (store_code = any (p_store_codes));
  insert into public.mc_user_store_access (user_id, store_code, role, active, assigned_by)
  select p_user_id, trim(selected.code), 'go', true, auth.uid()
    from unnest(p_store_codes) as selected(code)
  on conflict (user_id, store_code, role)
  do update set active = true, assigned_by = auth.uid();
  return jsonb_build_object('success', true, 'assigned_count', v_count);
end;
$$;
revoke all on function public.mc_set_go_store_assignments(uuid, text[]) from public, anon;
grant execute on function public.mc_set_go_store_assignments(uuid, text[]) to authenticated;
