# ProjectVetter AI

An **AI pre-supervisor** for Nigerian final-year university students. A student uploads each project chapter (`.docx` or `.pdf`), and **Dr. AI** reviews it against academic standards, returning a score, prioritised notes, concrete fixes, and exportable defense preparation materials before the work goes to a human supervisor.

## Repository Layout

```
backend/    FastAPI API (Python 3.12, Pydantic v2, ReportLab, python-pptx, python-docx)
frontend/   SvelteKit 2 + Svelte 5 + Vite 6 SPA / installable PWA (Node 22+)
supabase/   Numbered SQL migrations (tables, RLS policies, Storage bucket, RPCs)
scripts/    Dev utilities (e.g. icon generation)
docs/       PROGRESS.md, DECISIONS.md
vercel.json Vercel Services deployment config (frontend static + backend FastAPI)
```

---

## Local Setup

### 1. Backend (FastAPI)

```powershell
cd backend
python -m venv .venv
.venv\Scripts\python.exe -m pip install -e ".[dev]"
copy ..\.env.example .env      # Fill in your values locally. NEVER commit .env.
.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

Health & API docs:
- `GET http://localhost:8000/health` and `GET http://localhost:8000/api/v1/health`
- `http://localhost:8000/api/v1/docs` (disabled in `production`)

### 2. Frontend (SvelteKit + Vite)

```powershell
cd frontend
npm install
npm run dev                    # http://localhost:5173
```

---

## Environment Variables (Names Only)

Never commit `.env`, `.env.local`, service-role keys, or API keys.

### Backend (`backend/.env` & Vercel Backend Environment)
| Variable | Required | Purpose |
| :--- | :--- | :--- |
| `ENVIRONMENT` | Yes | `local`, `test`, `staging`, or `production` |
| `LOG_LEVEL` | No | Logging verbosity (`INFO` default) |
| `CORS_ORIGINS` | Yes | Comma-separated allowed frontend origins |
| `SUPABASE_URL` | Yes (prod) | Supabase project URL |
| `SUPABASE_ANON_KEY` | Yes (prod) | Supabase publishable/anon key |
| `SUPABASE_SERVICE_ROLE_KEY` | Recommended (prod) | Server-only key for `app_config` reads and full account deletion (`auth.users`). Never expose to the browser. |
| `SUPABASE_JWT_SECRET` | Optional | Legacy HS256 JWT secret (JWKS is used by default) |
| `STORAGE_BUCKET` | No | Private Storage bucket name (default `chapters`) |
| `LLM_PROVIDER` | No | `fake` (default when no key) or `gemini` |
| `LLM_API_KEY` | For live AI | Server-only Gemini API key |
| `LLM_MODEL` | No | Model name (default `gemini-2.5-flash`) |
| `PAYSTACK_SECRET_KEY` | Future | Server-only Paystack secret key (when payments enabled) |
| `PAYSTACK_PUBLIC_KEY` | Future | Paystack public key |
| `FRONTEND_URL` | No | Public frontend base URL |
| `FORMATLY_API_URL` | Optional | External Formatly formatting service URL |
| `SENTRY_DSN` | Optional (prod) | Sentry DSN for PII-scrubbed backend error reporting |
| `SENTRY_TRACES_SAMPLE_RATE` | No | Optional Sentry trace sample rate (`0.0` default) |

### Frontend (`frontend/.env` & Vercel Frontend Environment — Public Only)
| Variable | Required | Purpose |
| :--- | :--- | :--- |
| `PUBLIC_API_URL` | Yes | Backend API base URL (e.g. `/api/v1` on Vercel, `http://localhost:8000/api/v1` locally) |
| `PUBLIC_SUPABASE_URL` | Yes (prod) | Public Supabase project URL |
| `PUBLIC_SUPABASE_ANON_KEY` | Yes (prod) | Public Supabase publishable/anon key |
| `PUBLIC_SENTRY_DSN` | Optional (prod) | Public Sentry DSN for PII-scrubbed frontend error reporting |
| `PUBLIC_PLAUSIBLE_DOMAIN` | Optional (prod) | Plausible domain (e.g. `projectvetter.vercel.app`) for cookie-free funnel analytics |
| `PUBLIC_PLAUSIBLE_SCRIPT_URL` | Optional | Custom Plausible script URL (defaults to `https://plausible.io/js/script.tagged-events.js`) |
| `PUBLIC_UMAMI_WEBSITE_ID` | Optional | Umami website ID (alternative to Plausible) |
| `PUBLIC_UMAMI_SCRIPT_URL` | Optional | Umami script URL (required when using Umami) |

---

## Run, Build, Lint & Test Commands

### Backend (`cd backend`)
```powershell
.venv\Scripts\python.exe -m pytest -v
.venv\Scripts\ruff.exe check app tests
.venv\Scripts\mypy.exe app
```

### Frontend (`cd frontend`)
```powershell
npm run lint        # ESLint + design-token check (tokens.css only)
npm run check       # svelte-kit sync && svelte-check
npm test -- --run   # Vitest unit/component tests
npm run build       # Production static + PWA build
npm run test:e2e    # Playwright E2E suite (requires `npx playwright install chromium`)
```

---

## Deployment Notes (Vercel + Supabase)

- `vercel.json` deploys both services under one origin: `/api/*` routes to the FastAPI backend (`backend/app/main.py`) and all other routes serve the static SvelteKit SPA from `frontend/build`.
- All PDF (`reportlab`), PPTX (`python-pptx`), and DOCX (`python-docx`) export dependencies are pure Python — no extra OS system packages are needed on Vercel.
- On free/serverless hosts, the backend may cold-start after idle periods. The frontend pings `/api/v1/health` and displays a friendly **"Waking up the server, one moment…"** banner with a **Retry** button rather than a blank screen.

---

## Backing Up Supabase Before Running Migrations

Always take a backup before applying schema changes:

1. **Postgres Database Backup (Supabase Dashboard)**
   - Go to **Supabase Dashboard → Database → Backups**.
   - On Pro plans, click **Download** on the latest daily backup (or verify Point-in-Time Recovery is active).
   - On Free plans (where scheduled downloads are unavailable), export a logical SQL dump locally using the Supabase CLI or `pg_dump` with your connection string from **Project Settings → Database**:
     ```powershell
     # Using Supabase CLI (never commit the dump file!)
     supabase db dump --linked -f backup_schema.sql
     supabase db dump --linked --data-only -f backup_data.sql
     ```
2. **Storage Bucket Backup (`chapters`)**
   - Go to **Supabase Dashboard → Storage → `chapters`**.
   - Download important files manually or archive them with a service-role script into an encrypted local folder (never inside this Git repository).
3. **Verify & Restore (Disaster Recovery Runbook)**
   - **Enable & verify backups**: On Supabase Pro, confirm **Daily Backups** (and **Point-in-Time Recovery** if enabled) are active under **Database → Backups**. On Free plans, run the `supabase db dump` commands above weekly and store encrypted dumps outside Git.
   - **Restore Postgres**:
     - *Pro plan*: Open **Database → Backups**, pick the last healthy daily snapshot or PITR timestamp, and click **Restore** (or restore into a new staging project first to verify row counts).
     - *Free plan / SQL dump*: Create a fresh database or staging project and replay `psql "$DATABASE_URL" -f backup_schema.sql` followed by `psql "$DATABASE_URL" -f backup_data.sql`.
   - **Restore Storage**: Re-upload archived `chapters` bucket objects preserving the exact `{user_id}/{project_id}/ch{n}/...` paths so `chapter_versions.storage_path` references remain valid.
   - **Post-restore verification**: Check `/health`, sign in with a test student account, open a chapter review, and confirm a PDF/DOCX export succeeds before reopening traffic.

---

## Data Retention & Optional Scheduled Cleanup

| Data | Where stored | Retention |
| :--- | :--- | :--- |
| Profile (email, username, optional name/school/phone) | Postgres `profiles` + `auth.users` | Until the student deletes their account |
| Project, chapters, review reports, notes, Dr. AI chat | Postgres (`projects`, `chapters`, `vetting_reports`, `issues`, `coach_messages`) | Until the student deletes their account (cascades from `projects`) |
| Uploaded `.docx` / `.pdf` chapter versions | Private Supabase Storage bucket `chapters` | Until the student deletes their account (`DELETE /api/v1/me` removes all Storage objects recursively) |
| Daily usage counters | Postgres `usage_counters` | Retained per day for quota enforcement |

### Optional: Scheduled cleanup for old superseded chapter files
If you want to prune older non-latest chapter versions (for example, superseded uploads older than 180 days) to control Storage costs, you can schedule a monthly Supabase Edge Function or Python cron job using `SUPABASE_SERVICE_ROLE_KEY` that:
1. Queries `chapter_versions` where `created_at < now() - interval '180 days'` AND `id NOT IN (SELECT latest_version_id FROM chapters WHERE latest_version_id IS NOT NULL)`.
2. Deletes each `storage_path` from the `chapters` Storage bucket in batches of 100.
3. Updates or removes the expired `chapter_versions` metadata rows (only after notifying students in the Privacy Policy).
   - Keep backups outside the repo (and never commit `.sql` dumps containing user data).
   - To restore a logical dump to a staging/recovery database: `psql "<connection-string>" -f backup_schema.sql` followed by `backup_data.sql`.
