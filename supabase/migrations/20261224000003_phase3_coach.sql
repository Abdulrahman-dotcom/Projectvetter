-- Phase 3 schema: coach_messages for Dr. AI contextual chat + RLS.

create table if not exists public.coach_messages (
    id uuid primary key default gen_random_uuid(),
    user_id uuid not null references auth.users(id) on delete cascade,
    project_id uuid not null references public.projects(id) on delete cascade,
    chapter_id uuid references public.chapters(id) on delete cascade,
    role text not null check (role in ('user', 'assistant')),
    content text not null,
    tokens integer not null default 0,
    created_at timestamptz not null default now()
);

create index if not exists idx_coach_messages_chapter
    on public.coach_messages (user_id, chapter_id, created_at asc);

alter table public.coach_messages enable row level security;

drop policy if exists "coach_messages_select_own" on public.coach_messages;
create policy "coach_messages_select_own" on public.coach_messages
    for select using (user_id = auth.uid());

drop policy if exists "coach_messages_insert_own" on public.coach_messages;
create policy "coach_messages_insert_own" on public.coach_messages
    for insert with check (user_id = auth.uid());

drop policy if exists "coach_messages_delete_own" on public.coach_messages;
create policy "coach_messages_delete_own" on public.coach_messages
    for delete using (user_id = auth.uid());
