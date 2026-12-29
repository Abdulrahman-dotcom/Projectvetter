-- Cache LLM-generated likely defense panel questions per (project, chapter versions fingerprint).
-- Non-destructive migration: safe to run on existing databases.

create table if not exists public.panel_questions_cache (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users(id) on delete cascade,
  project_id uuid not null references public.projects(id) on delete cascade,
  chapters_fingerprint text not null,
  questions jsonb not null,
  model text not null default '',
  created_at timestamptz not null default now(),
  unique (project_id, chapters_fingerprint)
);

create index if not exists idx_panel_questions_cache_user_created
  on public.panel_questions_cache (user_id, created_at desc);

alter table public.panel_questions_cache enable row level security;

drop policy if exists "panel_questions_cache_owner_all" on public.panel_questions_cache;
create policy "panel_questions_cache_owner_all"
  on public.panel_questions_cache
  for all
  using (auth.uid() = user_id)
  with check (auth.uid() = user_id);

grant select, insert, update, delete on table public.panel_questions_cache to authenticated;
