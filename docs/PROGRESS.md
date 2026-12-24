# Progress

## Phase 4: Config-driven plans, entitlements, launch switch & Paystack ✅ (awaiting approval), 2026-12-24

**Done**
- **Supabase Phase 4 migration** (`supabase/migrations/20261224000004_phase4_billing.sql`):
  - Tables: `plans`, `plan_limits`, `entitlements`, `usage_events`, `payments`, `codes`, `code_redemptions`, with RLS policies.
  - Seeded config-driven plans (`starter` ₦0, `chapter_pass` ₦2,000, `project_pass` ₦7,500 highlighted + instalments, `priority` ₦13,500 + instalments) and launch fair-use caps (`3` vet runs/chapter/day, `30` Dr. AI messages/day, `1` export/account, `20%` Founding Student discount), all editable in Supabase without redeploying.
- **Centralised Entitlements Service** (`backend/app/services/entitlements.py`, `billing_store.py`):
  - Single `can_user_do(user, action)` / `enforce_entitlement()` service wired into chapter uploads and Dr. AI coach messages.
  - Launch mode (`payments_enabled = false` or `now < free_period_ends_at`) grants full access within fair-use caps; paid mode resolves active plan limits; existing reports and versions are never gated.
  - Every limit hit returns a friendly, specific message (`429` or `402`) with `limit`, `used`, `resets_at`, and `upgrade_options`.
- **Paystack & Codes** (`backend/app/services/payments/paystack.py`, `backend/app/api/billing.py`):
  - `GET /me/entitlements`, `GET /plans`, `POST /codes/validate` (promo, referral, department/group bundle codes; blocks self-referral), `POST /checkout` (automatic Founding Student 20% discount on first purchase + optional 2-instalment 50% split), `GET /payments/{ref}/verify`, and `POST /payments/paystack/webhook` (HMAC-SHA512 verified, idempotent by reference).
- **Frontend UI**:
  - `LaunchBanner.svelte` in `AppShell` showing free launch access and a countdown in the final 14 days.
  - `"Included free during launch"` value badge on Vetting Results.
  - Plans & Billing screen (`/plans`): hidden behind `payments_enabled` during launch; when enabled, shows anchor pricing ("Most popular" Project Pass + per-chapter comparison), Founding Student discount banner, code validator, 2-instalment toggle, and Paystack checkout + verification.
  - Referral code and billing link (when `payments_enabled = true`) on Profile.

**Test results (run 2026-12-24)**
- Backend pytest: **33 passed** (launch fair-use caps, existing reports stay readable, paid-mode starter/plan limits, Founding Student discount, promo/group/self-referral codes, 2-instalment split, Paystack HMAC-SHA512 webhook & idempotency, plus all Phase 0–3 suites). ruff check & format: clean. mypy strict: 0 issues across 49 source files.
- Frontend: eslint + token check: clean. svelte-check: 0 errors, 0 warnings. Vitest: **14 passed**. Playwright (Pixel 7 + Desktop Chrome, incl. Phase 1–4 E2E flows & WCAG 2 A/AA axe checks): **24 passed**.

**Next 3 tasks (Phase 5)**
1. Submit tab readiness & lock backend (`GET /projects/{id}/readiness`, `POST /projects/{id}/exports`, `GET /exports/{id}`) + `exports` table migration & RLS.
2. Thin `FormatlyClient` HTTP client (stubbed) behind `formatting_enabled` feature flag, enforcing 1 free export trial per account via `can_user_do("export")`.
3. Submit tab UI (`/submit`) with locked/unlocked readiness checklist, shortcut to next unfinished chapter, deadline upsell when all 5 chapters are ready (if `payments_enabled`), and tests.

---

## Phase 3: Re-upload version comparison & Dr. AI coach chat ✅ (approved), 2026-12-24
## Phase 2: Document parsing, vetting engine & results screen ✅ (approved), 2026-12-24
## Phase 1: Auth, profiles, project setup, chapters & secure upload ✅ (approved), 2026-12-24
## Phase 0: Scaffolding ✅ (approved), 2026-12-23
