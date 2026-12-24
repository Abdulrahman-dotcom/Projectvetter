-- Phase 2 schema: vetting_reports, issues, and Postgres-backed job queue
-- plus Row Level Security (RLS) policies and SKIP LOCKED claim function.

-- ---------------------------------------------------------------------------
-- 1. Vetting reports
-- ---------------------------------------------------------------------------
create table if not exists public.vetting_reports (
    id uuid primary key default gen_random_uuid(),
    chapter_version_id uuid not null references public.chapter_versions(id) on delete cascade,
    user_id uuid not null references auth.users(id) on delete cascade,
    chapter_type text not null check (chapter_type in ('intro', 'lit_review', 'method', 'results', 'conclusion')),
    text_hash text not null,
    overall_score smallint not null check (overall_score between 0 and 100),
    rubric_scores jsonb not null default '[]'::jsonb,
    summary text not null,
    comparison jsonb,
    model text not null,
    prompt_version text not null default 'v1',
    tokens_in integer not null default 0,
    tokens_out integer not null default 0,
    detail_level text not null default 'full' check (detail_level in ('full', 'limited')),
    created_at timestamptz not null default now()
);

create index if not exists idx_vetting_reports_version on public.vetting_reports (chapter_version_id);
create index if not exists idx_vetting_reports_cache
    on public.vetting_reports (user_id, text_hash, chapter_type, prompt_version);

alter table public.vetting_reports enable row level security;

drop policy if exists "vetting_reports_select_own" on public.vetting_reports;
create policy "vetting_reports_select_own" on public.vetting_reports
    for select using (user_id = auth.uid());

drop policy if exists "vetting_reports_insert_own" on public.vetting_reports;
create policy "vetting_reports_insert_own" on public.vetting_reports
    for insert with check (user_id = auth.uid());

drop policy if exists "vetting_reports_delete_own" on public.vetting_reports;
create policy "vetting_reports_delete_own" on public.vetting_reports
    for delete using (user_id = auth.uid());

-- ---------------------------------------------------------------------------
-- 2. Issues
-- ---------------------------------------------------------------------------
create table if not exists public.issues (
    id uuid primary key default gen_random_uuid(),
    report_id uuid not null references public.vetting_reports(id) on delete cascade,
    severity text not null check (severity in ('critical', 'major', 'minor')),
    category text not null,
    location_hint text not null default '',
    explanation text not null,
    suggested_fix text not null,
    status text not null default 'open' check (status in ('open', 'resolved')),
    created_at timestamptz not null default now()
);

create index if not exists idx_issues_report_id on public.issues (report_id);

alter table public.issues enable row level security;

drop policy if exists "issues_select_own" on public.issues;
create policy "issues_select_own" on public.issues
    for select using (
        exists (
            select 1 from public.vetting_reports r
            where r.id = issues.report_id and r.user_id = auth.uid()
        )
    );

drop policy if exists "issues_insert_own" on public.issues;
create policy "issues_insert_own" on public.issues
    for insert with check (
        exists (
            select 1 from public.vetting_reports r
            where r.id = issues.report_id and r.user_id = auth.uid()
        )
    );

-- ---------------------------------------------------------------------------
-- 3. Postgres-backed job queue (service-role only)
-- ---------------------------------------------------------------------------
create table if not exists public.jobs (
    id uuid primary key default gen_random_uuid(),
    user_id uuid not null references auth.users(id) on delete cascade,
    type text not null,
    payload jsonb not null default '{}'::jsonb,
    idempotency_key text not null unique,
    status text not null default 'pending' check (status in ('pending', 'running', 'completed', 'failed')),
    attempts integer not null default 0,
    max_attempts integer not null default 3,
    run_after timestamptz not null default now(),
    last_error text,
    result jsonb,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now()
);

create index if not exists idx_jobs_poll on public.jobs (status, run_after);
create index if not exists idx_jobs_user_id on public.jobs (user_id);

drop trigger if exists trg_jobs_updated_at on public.jobs;
create trigger trg_jobs_updated_at
    before update on public.jobs
    for each row execute function public.set_updated_at();

alter table public.jobs enable row level security;

-- Users can read status of their own jobs; mutations happen via backend/worker service role.
drop policy if exists "jobs_select_own" on public.jobs;
create policy "jobs_select_own" on public.jobs
    for select using (user_id = auth.uid());

-- Atomic SKIP LOCKED job claim for background workers (service role).
create or replace function public.claim_next_job(p_types text[] default null)
returns setof public.jobs
language plpgsql
security definer
set search_path = public
as $$
declare
    v_job public.jobs;
begin
    select * into v_job
    from public.jobs
    where status = 'pending'
      and run_after <= now()
      and (p_types is null or type = any(p_types))
    order by run_after asc, created_at asc
    for update skip locked
    limit 1;

    if not found then
        return;
    end if;

    update public.jobs
    set status = 'running',
        attempts = attempts + 1,
        updated_at = now()
    where id = v_job.id
    returning * into v_job;

    return next v_job;
end;
$$;
