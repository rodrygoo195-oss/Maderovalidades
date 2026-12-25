create table if not exists public.mc_global_product_catalog (
  id uuid primary key default gen_random_uuid(),
  product_name text not null,
  normalized_name text not null,
  unit text not null,
  unit_cost numeric(14,4),
  cost_status text not null default 'pending_review' check (cost_status in ('pending_review','approved','zero_cost','conflict','inactive')),
  source_batch text not null default 'manual_list_2026_12_25',
  source_line integer,
  source_text text,
  active boolean not null default true,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
create index if not exists mc_global_product_catalog_lookup_idx
  on public.mc_global_product_catalog (active, normalized_name, unit);
alter table public.mc_global_product_catalog enable row level security;
drop policy if exists "Authenticated users can read global product catalog" on public.mc_global_product_catalog;
create policy "Authenticated users can read global product catalog"
  on public.mc_global_product_catalog for select to authenticated using (true);
drop policy if exists "Admins manage global product catalog" on public.mc_global_product_catalog;
create policy "Admins manage global product catalog"
  on public.mc_global_product_catalog for all to authenticated
  using (exists (select 1 from public.mc_profiles p where p.id = auth.uid() and p.is_admin = true and p.status = 'active'))
  with check (exists (select 1 from public.mc_profiles p where p.id = auth.uid() and p.is_admin = true and p.status = 'active'));
