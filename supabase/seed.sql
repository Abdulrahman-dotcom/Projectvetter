-- Seed / default configuration values. Safe to re-run.
insert into public.app_config (key, value) values
    ('ready_score_threshold', '75'::jsonb),
    ('payments_enabled', 'false'::jsonb),
    ('formatting_enabled', 'false'::jsonb),
    ('free_period_ends_at', 'null'::jsonb),
    ('max_upload_mb', '10'::jsonb)
on conflict (key) do nothing;
