-- Phase 9: In-app student feedback table (insert-only for authenticated users; owner-readable only).
-- Safe, additive migration (no DROP/DELETE/TRUNCATE).

create table if not exists public.feedback (
    id uuid primary key default gen_random_uuid(),
    user_id uuid not null references auth.users(id) on delete cascade,
    page text not null,
    message text not null check (char_length(trim(message)) between 3 and 2000),
    created_at timestamptz not null default now()
);

create index if not exists idx_feedback_created_at on public.feedback (created_at desc);

alter table public.feedback enable row level security;

-- Authenticated students can submit feedback linked to their own user_id.
-- No SELECT/UPDATE/DELETE policy for regular users: only the project owner (service_role / dashboard) can read submissions.
do $$
begin
    if not exists (
        select 1
        from pg_policies
        where schemaname = 'public'
          and tablename = 'feedback'
          and policyname = 'feedback_insert_own'
    ) then
        create policy feedback_insert_own
            on public.feedback
            for insert
            to authenticated
            with check (auth.uid() = user_id);
    end if;
end $$;

grant insert on table public.feedback to authenticated;
