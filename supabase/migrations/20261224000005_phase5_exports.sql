-- Phase 5 schema: exports table for Final Submission (Formatly integration) + RLS.

create table if not exists public.exports (
    id uuid primary key default gen_random_uuid(),
    user_id uuid not null references auth.users(id) on delete cascade,
    project_id uuid not null references public.projects(id) on delete cascade,
    template text not null default 'general_academic',
    status text not null default 'queued' check (status in ('queued', 'processing', 'completed', 'failed')),
    integrity jsonb,
    storage_path text,
    formatly_job_id text,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now()
);

create index if not exists idx_exports_project on public.exports (project_id, created_at desc);

drop trigger if exists trg_exports_updated_at on public.exports;
create trigger trg_exports_updated_at
    before update on public.exports
    for each row execute function public.set_updated_at();

alter table public.exports enable row level security;

drop policy if exists "exports_select_own" on public.exports;
create policy "exports_select_own" on public.exports
    for select using (user_id = auth.uid());

drop policy if exists "exports_insert_own" on public.exports;
create policy "exports_insert_own" on public.exports
    for insert with check (user_id = auth.uid());
