-- À exécuter une fois dans Supabase > SQL Editor
create table if not exists public.cr_chantiers (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null default auth.uid() references auth.users(id) on delete cascade,
  nom text not null,
  client text,
  adresse text,
  created_at timestamptz not null default now()
);

create table if not exists public.cr_comptes_rendus (
  id uuid primary key default gen_random_uuid(),
  chantier_id uuid not null references public.cr_chantiers(id) on delete cascade,
  user_id uuid not null default auth.uid() references auth.users(id) on delete cascade,
  numero integer,
  date_cr date,
  nom_fichier text,
  fichier text,           -- Word encodé en base64
  created_at timestamptz not null default now()
);

create index if not exists cr_comptes_rendus_chantier_idx on public.cr_comptes_rendus (chantier_id, numero desc);

alter table public.cr_chantiers enable row level security;
alter table public.cr_comptes_rendus enable row level security;

drop policy if exists "cr_chantiers : mes lignes" on public.cr_chantiers;
create policy "cr_chantiers : mes lignes" on public.cr_chantiers
  for all to authenticated using (user_id = auth.uid()) with check (user_id = auth.uid());

drop policy if exists "cr_comptes_rendus : mes lignes" on public.cr_comptes_rendus;
create policy "cr_comptes_rendus : mes lignes" on public.cr_comptes_rendus
  for all to authenticated
  using (user_id = auth.uid())
  with check (user_id = auth.uid() and exists (select 1 from public.cr_chantiers c where c.id = chantier_id and c.user_id = auth.uid()));

-- Droits d'accès pour les utilisateurs connectés (les règles RLS ci-dessus les limitent à leurs lignes)
grant usage on schema public to authenticated;
grant select, insert, update, delete on public.cr_chantiers to authenticated;
grant select, insert, update, delete on public.cr_comptes_rendus to authenticated;
