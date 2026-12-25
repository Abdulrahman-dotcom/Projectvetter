-- Security hardening: pin search_path on set_updated_at() and revoke public/client
-- EXECUTE privileges on SECURITY DEFINER functions in the exposed public schema.

alter function public.set_updated_at() set search_path = public;

revoke execute on function public.handle_new_user() from public, anon, authenticated;

revoke execute on function public.claim_next_job(text[]) from public, anon, authenticated;
grant execute on function public.claim_next_job(text[]) to service_role;
