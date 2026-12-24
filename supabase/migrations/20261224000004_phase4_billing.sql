-- Phase 4 schema: config-driven plans, plan_limits, entitlements, usage_events,
-- payments, referral/promo/group codes, and code_redemptions + RLS + seed data.

-- ---------------------------------------------------------------------------
-- 1. Fair-use & launch config defaults in app_config (editable without redeploy)
-- ---------------------------------------------------------------------------
insert into public.app_config (key, value) values
    ('launch_vet_runs_per_chapter_per_day', '3'::jsonb),
    ('launch_coach_messages_per_day', '30'::jsonb),
    ('launch_exports_per_account', '1'::jsonb),
    ('founding_student_discount_pct', '20'::jsonb)
on conflict (key) do nothing;

-- ---------------------------------------------------------------------------
-- 2. Plans & Plan Limits (editable in Supabase without redeploy)
-- ---------------------------------------------------------------------------
create table if not exists public.plans (
    id uuid primary key default gen_random_uuid(),
    code text not null unique,
    name text not null,
    description text not null default '',
    price_kobo integer not null check (price_kobo >= 0),
    scope text not null check (scope in ('account', 'chapter', 'project')),
    is_highlighted boolean not null default false,
    allows_instalments boolean not null default false,
    features jsonb not null default '[]'::jsonb,
    active boolean not null default true,
    sort_order smallint not null default 0,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now()
);

alter table public.plans enable row level security;
drop policy if exists "plans_read_active" on public.plans;
create policy "plans_read_active" on public.plans
    for select using (active = true);

create table if not exists public.plan_limits (
    id uuid primary key default gen_random_uuid(),
    plan_id uuid not null references public.plans(id) on delete cascade,
    action text not null check (action in ('vet_run', 'reupload', 'coach_message', 'export')),
    limit_value integer, -- null means unlimited
    period text not null check (period in ('day', 'lifetime', 'none')),
    scope text not null check (scope in ('per_chapter', 'per_account')),
    detail_level text not null default 'full' check (detail_level in ('full', 'limited')),
    unique (plan_id, action)
);

alter table public.plan_limits enable row level security;
drop policy if exists "plan_limits_read_all" on public.plan_limits;
create policy "plan_limits_read_all" on public.plan_limits
    for select using (true);

-- ---------------------------------------------------------------------------
-- 3. Entitlements & Usage Events
-- ---------------------------------------------------------------------------
create table if not exists public.entitlements (
    id uuid primary key default gen_random_uuid(),
    user_id uuid not null references auth.users(id) on delete cascade,
    plan_id uuid not null references public.plans(id),
    chapter_id uuid references public.chapters(id) on delete set null,
    status text not null default 'active' check (status in ('active', 'expired', 'cancelled')),
    starts_at timestamptz not null default now(),
    expires_at timestamptz,
    source text not null default 'payment' check (source in ('payment', 'promo', 'referral', 'launch')),
    created_at timestamptz not null default now()
);

create index if not exists idx_entitlements_user on public.entitlements (user_id, status);
alter table public.entitlements enable row level security;

drop policy if exists "entitlements_select_own" on public.entitlements;
create policy "entitlements_select_own" on public.entitlements
    for select using (user_id = auth.uid());

create table if not exists public.usage_events (
    id uuid primary key default gen_random_uuid(),
    user_id uuid not null references auth.users(id) on delete cascade,
    action text not null check (action in ('vet_run', 'reupload', 'coach_message', 'export')),
    chapter_id uuid references public.chapters(id) on delete set null,
    occurred_at timestamptz not null default now()
);

create index if not exists idx_usage_events_lookup
    on public.usage_events (user_id, action, occurred_at desc);
alter table public.usage_events enable row level security;

drop policy if exists "usage_events_select_own" on public.usage_events;
create policy "usage_events_select_own" on public.usage_events
    for select using (user_id = auth.uid());

drop policy if exists "usage_events_insert_own" on public.usage_events;
create policy "usage_events_insert_own" on public.usage_events
    for insert with check (user_id = auth.uid());

-- ---------------------------------------------------------------------------
-- 4. Payments & Codes (referral, promo, department/group bundles)
-- ---------------------------------------------------------------------------
create table if not exists public.payments (
    id uuid primary key default gen_random_uuid(),
    user_id uuid not null references auth.users(id) on delete cascade,
    plan_id uuid not null references public.plans(id),
    chapter_id uuid references public.chapters(id) on delete set null,
    reference text not null unique,
    amount_kobo integer not null check (amount_kobo >= 0),
    currency text not null default 'NGN',
    status text not null default 'pending' check (status in ('pending', 'success', 'failed')),
    instalment_no smallint not null default 1,
    total_instalments smallint not null default 1,
    order_id text not null,
    applied_code text,
    founding_discount_applied boolean not null default false,
    raw jsonb,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now()
);

create index if not exists idx_payments_user on public.payments (user_id, created_at desc);
alter table public.payments enable row level security;

drop policy if exists "payments_select_own" on public.payments;
create policy "payments_select_own" on public.payments
    for select using (user_id = auth.uid());

create table if not exists public.codes (
    id uuid primary key default gen_random_uuid(),
    code text not null unique,
    kind text not null check (kind in ('referral', 'promo', 'group')),
    discount_pct smallint not null default 0 check (discount_pct between 0 and 100),
    discount_kobo integer not null default 0 check (discount_kobo >= 0),
    max_uses integer,
    uses_count integer not null default 0,
    expires_at timestamptz,
    owner_user_id uuid references auth.users(id) on delete set null,
    active boolean not null default true,
    created_at timestamptz not null default now()
);

alter table public.codes enable row level security;

create table if not exists public.code_redemptions (
    id uuid primary key default gen_random_uuid(),
    code_id uuid not null references public.codes(id) on delete cascade,
    user_id uuid not null references auth.users(id) on delete cascade,
    payment_id uuid references public.payments(id) on delete set null,
    redeemed_at timestamptz not null default now(),
    unique (code_id, user_id)
);

alter table public.code_redemptions enable row level security;
drop policy if exists "code_redemptions_select_own" on public.code_redemptions;
create policy "code_redemptions_select_own" on public.code_redemptions
    for select using (user_id = auth.uid());

-- ---------------------------------------------------------------------------
-- 5. Seed starter plans (NGN, stored in kobo = NGN * 100)
-- ---------------------------------------------------------------------------
insert into public.plans (code, name, description, price_kobo, scope, is_highlighted, allows_instalments, features, sort_order) values
    (
        'starter',
        'Starter (Free)',
        'Try Dr. AI on one chapter and get 1 free formatted export.',
        0,
        'account',
        false,
        false,
        '["Vet 1 chapter (score + top issues)", "1 free formatted export", "Always keep your existing reports"]'::jsonb,
        1
    ),
    (
        'chapter_pass',
        'Chapter Pass',
        'Full feedback and unlimited re-uploads for a single chapter.',
        200000,
        'chapter',
        false,
        false,
        '["Full rubric & issue breakdown for 1 chapter", "Unlimited re-uploads & version comparison", "Dr. AI coach chat for that chapter"]'::jsonb,
        2
    ),
    (
        'project_pass',
        'Project Pass',
        'Everything you need from Chapter 1 to Final Submission.',
        750000,
        'project',
        true,
        true,
        '["All 5 chapters (₦1,500/chapter)", "Unlimited re-uploads & version comparisons", "Dr. AI coach chat across all chapters", "Final Submission & 1 formatted export", "Optional 2-instalment payment"]'::jsonb,
        3
    ),
    (
        'priority',
        'Priority Pass',
        'Faster reviews, multiple formatted exports, and extended Dr. AI access.',
        1350000,
        'project',
        false,
        true,
        '["Everything in Project Pass", "Priority queue processing", "Up to 5 formatted exports", "Extended Dr. AI coach access", "Optional 2-instalment payment"]'::jsonb,
        4
    )
on conflict (code) do nothing;
