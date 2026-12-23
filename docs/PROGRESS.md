# Progress

## Phase 0: Scaffolding ✅ (awaiting approval), 2026-12-23

**Done**
- Repo layout: `backend/` (FastAPI), `frontend/` (SvelteKit SPA + PWA), `scripts/`, `docs/`, CI workflow.
- Backend: settings via env (`app/config.py`), request-ID middleware + logging (`app/logging.py`), CORS, `GET /api/v1/health`. Ruff, ruff-format and mypy (strict) are configured.
- Frontend: design tokens (`src/lib/styles/tokens.css`), global styles, `AppShell` with **bottom tab bar (mobile) / left sidebar (desktop)**, `FlowHeader` (back + step indicator), `AsyncState` (loading / empty / error+retry / slow-network hint), `OfflineBanner`, skip link, five placeholder screens, PWA manifest + service worker (app shell only), generated icons (`scripts/make_icons.py`).
- Lint rule `scripts/check-tokens.mjs`: fails on any hard-coded colour outside `tokens.css`.

**Test results (run 2026-12-23)**
- Backend pytest: **6 passed**. ruff: clean. mypy strict: no issues.
- Frontend: eslint + token check: clean. svelte-check: 0 errors, 0 warnings. Vitest: **9 passed**. Playwright (Pixel 7 + Desktop Chrome, incl. axe WCAG 2 A/AA scans): **16 passed**.

**Known issues / notes**
- In the agent sandbox, Python's asyncio cannot create its loopback socket pair, so backend tests and Playwright must be run from a normal terminal. This doesn't affect your machine or CI.
- Build prints `{@const}` deprecation warnings from SvelteKit's *generated* `root.svelte` (framework code, not ours) and one harmless Workbox "prerendered glob matched nothing" warning (we have no prerendered pages).
- Starlette warns that `httpx` with TestClient is deprecated in favour of `httpx2`; tests still pass. I'll revisit when FastAPI's docs settle on it.
- CI workflow written but not yet run (no GitHub remote yet).
- Supabase is not set up yet (Phase 1). Docker / Supabase CLI availability is unconfirmed.

**Next 3 tasks (Phase 1)**
1. Supabase migrations: profiles, projects, chapters, chapter_versions, app_config + RLS policies + storage bucket policies.
2. Auth (email OTP first), JWT verification in FastAPI, onboarding + profile screens.
3. Project setup flow, chapters list, secure upload with progress.

**Open decisions (from the plan)**: LLM provider, Supabase project, SMS/WhatsApp provider, hosting, GitHub remote, fair-use cap numbers, rubric source.
