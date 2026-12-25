-- Phase 1 core schema: profiles, projects, chapters, chapter_versions, app_config, devices
-- plus Row Level Security (RLS) and private Storage bucket policies.

create extension if not exists pgcrypto;

-- ---------------------------------------------------------------------------
-- 1. Config table (all business rules/thresholds live in DB, not code)
-- ---------------------------------------------------------------------------
create table if not exists public.app_config (
    key text primary key,
    value jsonb not null,
    updated_at timestamptz not null default now()
);

alter table public.app_config enable row level security;
-- No anon/authenticated policies on app_config: backend reads via service role
-- and exposes only safe public keys through GET /api/v1/config/public.

insert into public.app_config (key, value) values
    ('ready_score_threshold', '75'::jsonb),
    ('payments_enabled', 'false'::jsonb),
    ('formatting_enabled', 'false'::jsonb),
    ('free_period_ends_at', 'null'::jsonb),
    ('max_upload_mb', '10'::jsonb),
    ('default_chapter_titles', '[
        {"number": 1, "chapter_type": "intro", "title": "Introduction"},
        {"number": 2, "chapter_type": "lit_review", "title": "Literature Review"},
        {"number": 3, "chapter_type": "method", "title": "Methodology"},
        {"number": 4, "chapter_type": "results", "title": "Results and Discussion"},
        {"number": 5, "chapter_type": "conclusion", "title": "Summary, Conclusion and Recommendations"}
    ]'::jsonb)
on conflict (key) do nothing;

-- ---------------------------------------------------------------------------
-- 2. updated_at trigger helper
-- ---------------------------------------------------------------------------
create or replace function public.set_updated_at()
returns trigger
language plpgsql
as $$
begin
    new.updated_at = now();
    return new;
end;
$$;

-- ---------------------------------------------------------------------------
-- 3. Profiles
-- ---------------------------------------------------------------------------
create table if not exists public.profiles (
    user_id uuid primary key references auth.users(id) on delete cascade,
    full_name text not null default '',
    school text not null default '',
    department text not null default '',
    phone text,
    phone_verified_at timestamptz,
    is_founding_student boolean not null default false,
    referral_code text unique,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now()
);

drop trigger if exists trg_profiles_updated_at on public.profiles;
create trigger trg_profiles_updated_at
    before update on public.profiles
    for each row execute function public.set_updated_at();

alter table public.profiles enable row level security;

drop policy if exists "profiles_select_own" on public.profiles;
create policy "profiles_select_own" on public.profiles
    for select using (user_id = auth.uid());

drop policy if exists "profiles_insert_own" on public.profiles;
create policy "profiles_insert_own" on public.profiles
    for insert with check (user_id = auth.uid());

drop policy if exists "profiles_update_own" on public.profiles;
create policy "profiles_update_own" on public.profiles
    for update using (user_id = auth.uid()) with check (user_id = auth.uid());

drop policy if exists "profiles_delete_own" on public.profiles;
create policy "profiles_delete_own" on public.profiles
    for delete using (user_id = auth.uid());

-- Auto-create profile when a user signs up via Supabase Auth.
create or replace function public.handle_new_user()
returns trigger
language plpgsql
security definer
set search_path = public
as $$
declare
    v_free_end_text text;
    v_is_founding boolean := true;
    v_code text;
begin
    begin
        select value #>> '{}' into v_free_end_text
        from public.app_config
        where key = 'free_period_ends_at';

        if v_free_end_text is not null and v_free_end_text <> 'null' and v_free_end_text <> '' then
            v_is_founding := now() < v_free_end_text::timestamptz;
        end if;
    exception when others then
        v_is_founding := true;
    end;

    -- Built-in md5 avoids pgcrypto schema lookup issues on Supabase.
    v_code := upper(substr(md5(new.id::text || clock_timestamp()::text || random()::text), 1, 8));

    insert into public.profiles (user_id, is_founding_student, referral_code)
    values (new.id, v_is_founding, v_code)
    on conflict (user_id) do nothing;

    return new;
end;
$$;

drop trigger if exists on_auth_user_created on auth.users;
create trigger on_auth_user_created
    after insert on auth.users
    for each row execute function public.handle_new_user();

-- ---------------------------------------------------------------------------
-- 4. Projects
-- ---------------------------------------------------------------------------
create table if not exists public.projects (
    id uuid primary key default gen_random_uuid(),
    user_id uuid not null references auth.users(id) on delete cascade,
    topic text not null,
    school text not null,
    department text not null,
    supervisor_name text not null default '',
    status text not null default 'active' check (status in ('active', 'completed', 'archived')),
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now()
);

create unique index if not exists uq_projects_one_active_per_user
    on public.projects (user_id)
    where status = 'active';

create index if not exists idx_projects_user_id on public.projects (user_id);

drop trigger if exists trg_projects_updated_at on public.projects;
create trigger trg_projects_updated_at
    before update on public.projects
    for each row execute function public.set_updated_at();

alter table public.projects enable row level security;

drop policy if exists "projects_select_own" on public.projects;
create policy "projects_select_own" on public.projects
    for select using (user_id = auth.uid());

drop policy if exists "projects_insert_own" on public.projects;
create policy "projects_insert_own" on public.projects
    for insert with check (user_id = auth.uid());

drop policy if exists "projects_update_own" on public.projects;
create policy "projects_update_own" on public.projects
    for update using (user_id = auth.uid()) with check (user_id = auth.uid());

drop policy if exists "projects_delete_own" on public.projects;
create policy "projects_delete_own" on public.projects
    for delete using (user_id = auth.uid());

-- ---------------------------------------------------------------------------
-- 5. Chapters & Chapter Versions
-- ---------------------------------------------------------------------------
create table if not exists public.chapters (
    id uuid primary key default gen_random_uuid(),
    project_id uuid not null references public.projects(id) on delete cascade,
    number smallint not null check (number between 1 and 5),
    title text not null,
    chapter_type text not null check (chapter_type in ('intro', 'lit_review', 'method', 'results', 'conclusion')),
    status text not null default 'not_started' check (status in ('not_started', 'uploaded', 'vetting', 'needs_fixes', 'ready')),
    marked_ready_manually boolean not null default false,
    current_version_id uuid,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now(),
    unique (project_id, number)
);

create index if not exists idx_chapters_project_id on public.chapters (project_id);

drop trigger if exists trg_chapters_updated_at on public.chapters;
create trigger trg_chapters_updated_at
    before update on public.chapters
    for each row execute function public.set_updated_at();

alter table public.chapters enable row level security;

drop policy if exists "chapters_select_own" on public.chapters;
create policy "chapters_select_own" on public.chapters
    for select using (
        exists (
            select 1 from public.projects p
            where p.id = chapters.project_id and p.user_id = auth.uid()
        )
    );

drop policy if exists "chapters_insert_own" on public.chapters;
create policy "chapters_insert_own" on public.chapters
    for insert with check (
        exists (
            select 1 from public.projects p
            where p.id = chapters.project_id and p.user_id = auth.uid()
        )
    );

drop policy if exists "chapters_update_own" on public.chapters;
create policy "chapters_update_own" on public.chapters
    for update using (
        exists (
            select 1 from public.projects p
            where p.id = chapters.project_id and p.user_id = auth.uid()
        )
    ) with check (
        exists (
            select 1 from public.projects p
            where p.id = chapters.project_id and p.user_id = auth.uid()
        )
    );

drop policy if exists "chapters_delete_own" on public.chapters;
create policy "chapters_delete_own" on public.chapters
    for delete using (
        exists (
            select 1 from public.projects p
            where p.id = chapters.project_id and p.user_id = auth.uid()
        )
    );

create table if not exists public.chapter_versions (
    id uuid primary key default gen_random_uuid(),
    chapter_id uuid not null references public.chapters(id) on delete cascade,
    version_no integer not null check (version_no >= 1),
    original_filename text not null,
    storage_path text not null,
    file_type text not null check (file_type in ('docx', 'pdf')),
    size_bytes bigint not null check (size_bytes > 0),
    text_hash text not null,
    word_count integer,
    structure jsonb,
    uploaded_at timestamptz not null default now(),
    created_at timestamptz not null default now(),
    unique (chapter_id, version_no)
);

create index if not exists idx_chapter_versions_chapter_id on public.chapter_versions (chapter_id);

do $$
begin
    if not exists (
        select 1 from pg_constraint where conname = 'fk_chapters_current_version'
    ) then
        alter table public.chapters
            add constraint fk_chapters_current_version
            foreign key (current_version_id)
            references public.chapter_versions(id)
            on delete set null;
    end if;
end $$;

alter table public.chapter_versions enable row level security;

drop policy if exists "chapter_versions_select_own" on public.chapter_versions;
create policy "chapter_versions_select_own" on public.chapter_versions
    for select using (
        exists (
            select 1 from public.chapters c
            join public.projects p on p.id = c.project_id
            where c.id = chapter_versions.chapter_id and p.user_id = auth.uid()
        )
    );

drop policy if exists "chapter_versions_insert_own" on public.chapter_versions;
create policy "chapter_versions_insert_own" on public.chapter_versions
    for insert with check (
        exists (
            select 1 from public.chapters c
            join public.projects p on p.id = c.project_id
            where c.id = chapter_versions.chapter_id and p.user_id = auth.uid()
        )
    );

drop policy if exists "chapter_versions_delete_own" on public.chapter_versions;
create policy "chapter_versions_delete_own" on public.chapter_versions
    for delete using (
        exists (
            select 1 from public.chapters c
            join public.projects p on p.id = c.project_id
            where c.id = chapter_versions.chapter_id and p.user_id = auth.uid()
        )
    );

-- ---------------------------------------------------------------------------
-- 6. Devices (soft limit on accounts per device)
-- ---------------------------------------------------------------------------
create table if not exists public.devices (
    id uuid primary key default gen_random_uuid(),
    user_id uuid not null references auth.users(id) on delete cascade,
    device_hash text not null,
    first_seen timestamptz not null default now(),
    unique (user_id, device_hash)
);

alter table public.devices enable row level security;

drop policy if exists "devices_own" on public.devices;
create policy "devices_own" on public.devices
    for all using (user_id = auth.uid()) with check (user_id = auth.uid());

-- ---------------------------------------------------------------------------
-- 7. Private Storage bucket for uploaded chapter files
-- ---------------------------------------------------------------------------
insert into storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
values (
    'chapters',
    'chapters',
    false,
    10485760,
    array[
        'application/pdf',
        'application/vnd.openxmlformats-officedocument.wordprocessingml.document'
    ]
)
on conflict (id) do update set
    public = excluded.public,
    file_size_limit = excluded.file_size_limit,
    allowed_mime_types = excluded.allowed_mime_types;

drop policy if exists "chapters_storage_select_own" on storage.objects;
create policy "chapters_storage_select_own" on storage.objects
    for select to authenticated
    using (
        bucket_id = 'chapters'
        and (storage.foldername(name))[1] = auth.uid()::text
    );

drop policy if exists "chapters_storage_insert_own" on storage.objects;
create policy "chapters_storage_insert_own" on storage.objects
    for insert to authenticated
    with check (
        bucket_id = 'chapters'
        and (storage.foldername(name))[1] = auth.uid()::text
    );

drop policy if exists "chapters_storage_delete_own" on storage.objects;
create policy "chapters_storage_delete_own" on storage.objects
    for delete to authenticated
    using (
        bucket_id = 'chapters'
        and (storage.foldername(name))[1] = auth.uid()::text
    );
