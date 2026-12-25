-- Switch auth support to username + password with a protected is_admin flag
-- and a default confirmed admin account.

alter table public.profiles
    add column if not exists username text unique,
    add column if not exists is_admin boolean not null default false;

-- Prevent regular users from escalating their own is_admin flag via PostgREST.
create or replace function public.prevent_is_admin_escalation()
returns trigger
language plpgsql
set search_path = public
as $$
begin
    if new.is_admin is distinct from old.is_admin
       and current_setting('request.jwt.claim.role', true) in ('anon', 'authenticated') then
        raise exception 'You cannot modify admin status.';
    end if;
    return new;
end;
$$;

drop trigger if exists trg_profiles_protect_admin on public.profiles;
create trigger trg_profiles_protect_admin
    before update on public.profiles
    for each row execute function public.prevent_is_admin_escalation();

-- Keep handle_new_user() populating username automatically.
create or replace function public.handle_new_user()
returns trigger
language plpgsql
security definer
set search_path = public, extensions
as $$
declare
    v_free_end_text text;
    v_is_founding boolean := false;
    v_code text;
    v_username text;
begin
    select value #>> '{}' into v_free_end_text
    from public.app_config
    where key = 'free_period_ends_at';

    if v_free_end_text is not null and v_free_end_text <> 'null' and v_free_end_text <> '' then
        if now() < v_free_end_text::timestamptz then
            v_is_founding := true;
        end if;
    else
        v_is_founding := true;
    end if;

    v_code := upper(substr(encode(extensions.gen_random_bytes(6), 'hex'), 1, 8));
    v_username := lower(trim(coalesce(
        nullif(new.raw_user_meta_data->>'username', ''),
        split_part(coalesce(new.email, ''), '@', 1)
    )));
    if v_username = '' then
        v_username := 'user_' || substr(replace(new.id::text, '-', ''), 1, 8);
    end if;

    insert into public.profiles (user_id, username, is_founding_student, referral_code)
    values (new.id, v_username, v_is_founding, v_code)
    on conflict (user_id) do nothing;

    return new;
end;
$$;

revoke execute on function public.handle_new_user() from public, anon, authenticated;

-- Seed default confirmed admin user: username "admin" (admin@projectvetter.local) / password "Admin@2026!"
-- Change this password in Supabase Dashboard -> Authentication -> Users before production launch.
do $$
declare
    v_admin_id uuid;
    v_admin_email text := 'admin@projectvetter.local';
begin
    select id into v_admin_id from auth.users where email = v_admin_email;

    if v_admin_id is null then
        v_admin_id := gen_random_uuid();

        insert into auth.users (
            instance_id,
            id,
            aud,
            role,
            email,
            encrypted_password,
            email_confirmed_at,
            raw_app_meta_data,
            raw_user_meta_data,
            created_at,
            updated_at,
            confirmation_token,
            email_change,
            email_change_token_new,
            recovery_token
        ) values (
            '00000000-0000-0000-0000-000000000000',
            v_admin_id,
            'authenticated',
            'authenticated',
            v_admin_email,
            extensions.crypt('Admin@2026!', extensions.gen_salt('bf')),
            now(),
            '{"provider":"email","providers":["email"],"role":"admin"}'::jsonb,
            '{"username":"admin"}'::jsonb,
            now(),
            now(),
            '',
            '',
            '',
            ''
        );

        insert into auth.identities (
            id,
            user_id,
            identity_data,
            provider,
            provider_id,
            last_sign_in_at,
            created_at,
            updated_at
        ) values (
            gen_random_uuid(),
            v_admin_id,
            jsonb_build_object('sub', v_admin_id::text, 'email', v_admin_email),
            'email',
            v_admin_id::text,
            now(),
            now(),
            now()
        );
    end if;

    update public.profiles
    set username = 'admin',
        full_name = case when full_name = '' then 'Admin' else full_name end,
        is_admin = true
    where user_id = v_admin_id;
end $$;
