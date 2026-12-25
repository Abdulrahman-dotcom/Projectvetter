-- Fix handle_new_user() trigger: qualify pgcrypto's gen_random_bytes with the
-- extensions schema (where Supabase installs pgcrypto) so new user signup succeeds.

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
begin
    select value #>> '{}' into v_free_end_text
    from public.app_config
    where key = 'free_period_ends_at';

    if v_free_end_text is not null and v_free_end_text <> 'null' and v_free_end_text <> '' then
        if now() < v_free_end_text::timestamptz then
            v_is_founding := true;
        end if;
    else
        -- Before launch date is locked, early signups count as founding students.
        v_is_founding := true;
    end if;

    v_code := upper(substr(encode(extensions.gen_random_bytes(6), 'hex'), 1, 8));

    insert into public.profiles (user_id, is_founding_student, referral_code)
    values (new.id, v_is_founding, v_code)
    on conflict (user_id) do nothing;

    return new;
end;
$$;

revoke execute on function public.handle_new_user() from public, anon, authenticated;
