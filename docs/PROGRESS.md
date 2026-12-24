# Progress

## Phase 5: Submit tab readiness, lock logic & feature-flagged Formatly client ✅ (awaiting approval), 2026-12-24

**Done**
- **Supabase Phase 5 migration** (`supabase/migrations/20261224000005_phase5_exports.sql`):
  - `exports` table (`project_id`, `template`, `status`, `integrity`, `storage_path`, `formatly_job_id`) with `user_id = auth.uid()` RLS policies.
- **Formatly HTTP client (stubbed, behind `formatting_enabled` flag)** (`backend/app/services/formatly_client.py`):
  - Thin async HTTP client targeting Formatly's `/api/jobs` API without merging or modifying the separate `../formatly` repo.
  - Runs in deterministic stub mode when `FORMATLY_API_URL` is unset; verified against `httpx.MockTransport` for the live HTTP contract.
- **Submit & readiness APIs** (`backend/app/api/submit.py`):
  - `GET /api/v1/projects/{project_id}/readiness`: locked until all 5 chapters are `ready`, returns readiness checklist, scores, manual-ready warnings, and shortcut to the next unfinished chapter.
  - `POST /api/v1/projects/{project_id}/exports`: returns `503` while `formatting_enabled = false`, `409` while locked, enforces 1-free-export trial via `can_user_do("export")`, and records usage.
  - `GET /api/v1/exports/{export_id}` with cross-user isolation.
- **Submit tab UI** (`frontend/src/routes/submit/+page.svelte`):
  - Locked view with readiness progress, direct shortcut to the next unfinished chapter, and full 5-chapter checklist.
  - Unlocked view when all 5 chapters are `ready`, with deadline upsell (when `payments_enabled = true`), clean "coming soon" notice while `formatting_enabled = false`, and General Academic Template export trigger + export history when `formatting_enabled = true`.

**Final MVP test results (run 2026-12-24)**
- Backend pytest: **35 passed**. `ruff check`, `ruff format --check`, and `mypy --strict` (52 source files): clean.
- Frontend: `eslint`, `check-tokens` (zero hard-coded colours), and `svelte-check` (0 errors, 0 warnings): clean. Vitest: **14 passed**.
- Playwright E2E (Pixel 7 mobile + Desktop Chrome, Phases 0–5 + WCAG 2 A/AA axe scans): **26 passed**.

**Ready for launch deployment**
1. Run the 5 SQL migrations (`supabase/migrations/20261224000001..05`) in Supabase (`https://cpxpuxansmynwgpzgxhp.supabase.co`).
2. Add your Supabase, Gemini, and Paystack test/live keys to `backend/.env` and `frontend/.env` (or Render/Vercel env vars).
3. Push the repo to GitHub (`Abdulrahman-dotcom`) so CI runs automatically on every push.

---

## Phase 4: Config-driven plans, entitlements, launch switch & Paystack ✅ (approved), 2026-12-24
## Phase 3: Re-upload version comparison & Dr. AI coach chat ✅ (approved), 2026-12-24
## Phase 2: Document parsing, vetting engine & results screen ✅ (approved), 2026-12-24
## Phase 1: Auth, profiles, project setup, chapters & secure upload ✅ (approved), 2026-12-24
## Phase 0: Scaffolding ✅ (approved), 2026-12-23
