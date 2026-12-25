-- Grant least-privilege table access to `authenticated` (and `anon` for plans catalogue).
-- Every user table remains protected by Row Level Security (user_id = auth.uid()).

grant usage on schema public to anon, authenticated;

-- User-owned tables (all protected by strict user_id = auth.uid() RLS policies)
grant select, insert, update, delete on table public.profiles to authenticated;
grant select, insert, update, delete on table public.projects to authenticated;
grant select, insert, update, delete on table public.chapters to authenticated;
grant select, insert, delete on table public.chapter_versions to authenticated;
grant select, insert, update, delete on table public.devices to authenticated;
grant select, insert, delete on table public.vetting_reports to authenticated;
grant select, insert on table public.issues to authenticated;
grant select, insert, delete on table public.coach_messages to authenticated;
grant select, insert on table public.usage_events to authenticated;
grant select, insert on table public.exports to authenticated;

-- Read-only tables for authenticated users (mutations via service_role only)
grant select on table public.jobs to authenticated;
grant select on table public.entitlements to authenticated;
grant select on table public.payments to authenticated;
grant select on table public.code_redemptions to authenticated;

-- Publicly readable catalogue tables (filtered by active = true RLS)
grant select on table public.plans to anon, authenticated;
grant select on table public.plan_limits to anon, authenticated;
