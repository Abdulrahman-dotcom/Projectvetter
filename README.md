# ProjectVetter AI

An **AI pre-supervisor** for final-year university students. A student uploads each project chapter, and **Dr. AI** reviews it against academic standards. It returns a score, a prioritised list of issues and concrete fixes, so the chapter is in better shape before it reaches the human supervisor.

> Status: **Phase 4 (config-driven plans, entitlements, fair-use caps, launch switch & Paystack)** — awaiting approval. See [docs/PROGRESS.md](docs/PROGRESS.md).

## Repository layout

```
backend/    FastAPI API (+ background worker from Phase 2)   Python 3.12
frontend/   SvelteKit SPA, installable PWA                     Node 22+
supabase/   SQL migrations (tables, RLS, storage bucket) + seed
scripts/    Dev utilities (e.g. make_icons.py)
docs/       PROGRESS.md (where we are), DECISIONS.md (why)
.github/    CI: lint, type-check, unit + e2e tests
```

Formatting (the Formatly engine) is a **separate service** in `../formatly`. This repo will only call its HTTP API, behind a feature flag (Phase 5).

## Running locally (Windows PowerShell)

### Backend

```powershell
cd backend
python -m venv .venv
.venv\Scripts\python.exe -m pip install -e ".[dev]"
copy ..\.env.example .env      # then fill in values as phases need them
.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
# http://localhost:8000/api/v1/health    http://localhost:8000/api/v1/docs
```

Checks:

```powershell
.venv\Scripts\python.exe -m pytest
.venv\Scripts\python.exe -m ruff check . ; .venv\Scripts\python.exe -m ruff format --check . ; .venv\Scripts\python.exe -m mypy app
```

### Frontend

```powershell
cd frontend
npm install
npm run dev          # http://localhost:5173
```

Checks:

```powershell
npm run lint         # eslint + "no hard-coded colours" token check
npm run check        # svelte-check / TypeScript
npm test             # Vitest component tests
npx playwright install chromium   # first time only
npm run test:e2e     # Playwright, mobile (Pixel 7) + desktop
```

## Design system

All colours, type, spacing, radii and shadows live in [`frontend/src/lib/styles/tokens.css`](frontend/src/lib/styles/tokens.css). Components must use `var(--…)` tokens. `npm run lint` fails if a hex/rgb/hsl colour appears anywhere else.

Navigation: **bottom tab bar** on mobile (< 768px) and a **left sidebar** on desktop, with the same five items: Home · Chapters · Dr. AI · Submit · Profile. Multi-step flows use `FlowHeader` (back arrow + step indicator). Every screen uses `AsyncState` for its loading / empty / error / slow-network states.

## Configuration

Infrastructure settings come from environment variables (see [`.env.example`](.env.example)). **Business values** (prices, limits, the 75% ready threshold, free-launch end date, feature flags) live in the database (`app_config`, `plans`, `plan_limits`, added in Phase 1/4), so they can be changed without a redeploy.
