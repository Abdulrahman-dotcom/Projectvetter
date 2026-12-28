-- Unique usernames (3-20 chars, lowercase letters, numbers, underscores),
-- safe backfill for existing users, collision-safe sign-up trigger,
-- and secure SECURITY DEFINER helpers for availability checks and login resolution.
-- NOTE: Contains no DROP, DELETE, or TRUNCATE statements.

-- 1. Ensure username column exists on public.profiles
alter table public.profiles
    add column if not exists username text;

-- 2. Helper to sanitize a candidate string into a valid 3-20 char username base
create or replace function public.sanitize_username_base(p_raw text, p_user_id uuid)
returns text
language plpgsql
immutable
set search_path = public
as $$
declare
    v_clean text;
begin
    v_clean := lower(trim(coalesce(p_raw, '')));
    -- Strip email domain if an email was passed
    if position('@' in v_clean) > 0 then
        v_clean := split_part(v_clean, '@', 1);
    end if;
    -- Replace disallowed characters with underscores and collapse repeats
    v_clean := regexp_replace(v_clean, '[^a-z0-9_]+', '_', 'g');
    v_clean := regexp_replace(v_clean, '_+', '_', 'g');
    v_clean := trim(both '_' from v_clean);
    v_clean := left(v_clean, 20);

    if length(v_clean) < 3 then
        v_clean := 'user_' || left(replace(p_user_id::text, '-', ''), 8);
    end if;

    return v_clean;
end;
$$;

revoke execute on function public.sanitize_username_base(text, uuid) from public, anon, authenticated;

-- 3. Helper to pick a unique username given a preferred base (adds numeric suffix if taken)
create or replace function public.pick_unique_username(p_raw text, p_user_id uuid)
returns text
language plpgsql
security definer
set search_path = public
as $$
declare
    v_base text;
    v_candidate text;
    v_suffix integer := 2;
    v_suffix_str text;
begin
    v_base := public.sanitize_username_base(p_raw, p_user_id);
    v_candidate := v_base;

    while exists (
        select 1
        from public.profiles
        where lower(username) = lower(v_candidate)
          and user_id <> p_user_id
    ) loop
        v_suffix_str := '_' || v_suffix::text;
        v_candidate := left(v_base, 20 - length(v_suffix_str)) || v_suffix_str;
        v_suffix := v_suffix + 1;
        if v_suffix > 1000 then
            v_candidate := 'user_' || left(replace(p_user_id::text, '-', ''), 12);
            exit;
        end if;
    end loop;

    return v_candidate;
end;
$$;

revoke execute on function public.pick_unique_username(text, uuid) from public, anon, authenticated;

-- 4. Backfill existing users whose profile username is NULL or invalid format
do $$
declare
    r record;
    v_source text;
    v_final text;
begin
    for r in
        select p.user_id, p.username, u.email, u.raw_user_meta_data
        from public.profiles p
        join auth.users u on u.id = p.user_id
        where p.username is null
           or p.username !~ '^[a-z0-9_]{3,20}$'
        order by p.created_at asc, p.user_id asc
    loop
        v_source := coalesce(
            nullif(trim(r.username), ''),
            nullif(trim(r.raw_user_meta_data->>'username'), ''),
            split_part(coalesce(r.email, ''), '@', 1)
        );
        v_final := public.pick_unique_username(v_source, r.user_id);
        update public.profiles
        set username = v_final
        where user_id = r.user_id;
    end loop;
end $$;

-- 5. Enforce case-insensitive uniqueness and allowed format via index + check constraint
create unique index if not exists uq_profiles_username_lower
    on public.profiles (lower(username));

do $$
begin
    if not exists (
        select 1
        from pg_constraint
        where conname = 'chk_profiles_username_format'
          and conrelid = 'public.profiles'::regclass
    ) then
        alter table public.profiles
            add constraint chk_profiles_username_format
            check (username is null or username ~ '^[a-z0-9_]{3,20}$');
    end if;
end $$;

-- 6. Update handle_new_user() trigger so sign-up stores the username safely and
--    never fails due to a missing or colliding username.
create or replace function public.handle_new_user()
returns trigger
language plpgsql
security definer
set search_path = public, extensions
as $$
declare
    v_free_end_text text;
    v_is_founding boolean := true;
    v_code text;
    v_requested text;
    v_username text;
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

    v_code := upper(substr(md5(new.id::text || clock_timestamp()::text || random()::text), 1, 8));
    v_requested := coalesce(
        nullif(trim(new.raw_user_meta_data->>'username'), ''),
        split_part(coalesce(new.email, ''), '@', 1)
    );
    v_username := public.pick_unique_username(v_requested, new.id);

    begin
        insert into public.profiles (user_id, username, is_founding_student, referral_code)
        values (new.id, v_username, v_is_founding, v_code)
        on conflict (user_id) do nothing;
    exception when unique_violation then
        -- Fallback if a concurrent sign-up claimed the same username simultaneously
        v_username := 'user_' || left(replace(new.id::text, '-', ''), 12);
        insert into public.profiles (user_id, username, is_founding_student, referral_code)
        values (new.id, v_username, v_is_founding, v_code)
        on conflict (user_id) do nothing;
    end;

    return new;
end;
$$;

revoke execute on function public.handle_new_user() from public, anon, authenticated;

-- 7. Live username availability check (returns boolean only; leaks no user data)
create or replace function public.is_username_available(p_username text)
returns boolean
language plpgsql
security definer
set search_path = public
as $$
declare
    v_clean text;
begin
    v_clean := lower(trim(coalesce(p_username, '')));
    if v_clean !~ '^[a-z0-9_]{3,20}$' then
        return false;
    end if;
    return not exists (
        select 1
        from public.profiles
        where lower(username) = v_clean
    );
end;
$$;

revoke execute on function public.is_username_available(text) from public;
grant execute on function public.is_username_available(text) to anon, authenticated;

-- 8. Server-side username-to-email resolver for password sign-in.
--    Called only by FastAPI POST /api/v1/auth/signin (never by the browser).
create or replace function public.resolve_login_email(p_username text)
returns text
language plpgsql
security definer
set search_path = public, auth
as $$
declare
    v_clean text;
    v_email text;
begin
    v_clean := lower(trim(coalesce(p_username, '')));
    if v_clean !~ '^[a-z0-9_]{3,20}$' then
        return null;
    end if;

    select u.email into v_email
    from public.profiles p
    join auth.users u on u.id = p.user_id
    where lower(p.username) = v_clean
    limit 1;

    return v_email;
end;
$$;

revoke execute on function public.resolve_login_email(text) from public;
grant execute on function public.resolve_login_email(text) to anon, authenticated, service_role;
