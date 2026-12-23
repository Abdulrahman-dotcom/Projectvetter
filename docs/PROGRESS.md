# Progress

## Phase 1: Auth, profiles, project setup, chapters & secure upload ✅ (awaiting approval), 2026-12-24

**Done**
- **Supabase SQL migration** (`supabase/migrations/20261224000001_phase1_core.sql`) + `supabase/seed.sql`:
  - Tables: `app_config`, `profiles`, `projects`, `chapters`, `chapter_versions`, `devices`.
  - Strict Row Level Security (`user_id = auth.uid()` directly or via parent project) on all user tables.
  - Auto-profile trigger on signup (`is_founding_student` set automatically during launch window, unique referral code generated).
  - Private `chapters` Storage bucket (10 MB cap, `.docx` and `.pdf` only) with per-user folder RLS policies.
- **Backend APIs** (`backend/app/`):
  - Supabase JWT verification (`app/auth/jwt.py`: JWKS RS256/ES256, HS256 fallback, local/test dev token support).
  - Repository layer (`app/db/repository.py`): `SupabaseDataStore` forwards the user's JWT so Postgres RLS and Storage RLS apply on every call; `InMemoryDataStore` mirrors the same isolation rules for tests.
  - Upload security (`app/services/upload_security.py`): validates extension, size cap, magic bytes, rejects encrypted PDFs, macro-enabled `.docx` (`vbaProject.bin`), zip bombs, and path-traversal filenames; SHA-256 hash computed; sliding-window upload rate limiter (`app/services/rate_limit.py`).
  - Endpoints: `GET /config/public`, `GET/PATCH/DELETE /me` (delete-my-data), `GET /projects/current`, `POST /projects`, `PATCH /projects/{id}`, `GET /projects/{id}/chapters`, `GET/PATCH /chapters/{id}`, `GET/POST /chapters/{id}/versions`.
- **Frontend screens** (`frontend/src/`):
  - Auth store (`auth.svelte.ts`) using `@supabase/supabase-js` Email OTP (with a clear local preview mode when `PUBLIC_SUPABASE_ANON_KEY` is not yet set).
  - Typed API client (`client.ts`) with real `XMLHttpRequest` upload progress.
  - Screens: Sign in (`/login`), Home dashboard with "Your Next Step" card & progress (`/`), 2-step Project setup (`/setup`), Chapters list (`/chapters`), Chapter upload with drag-and-drop, progress bar & version history (`/chapters/[id]/upload`), Profile & Delete-my-data (`/profile`).
  - Shared `StatusBadge` component; zero hard-coded colours verified by `check-tokens.mjs`.

**Test results (run 2026-12-24)**
- Backend pytest: **21 passed** (health, config, auth, profile/delete-my-data, project setup, chapter uploads, cross-user RLS isolation contract, upload security). ruff check & format: clean. mypy strict: 0 issues across 21 source files.
- Frontend: eslint + token check: clean. svelte-check: 0 errors, 0 warnings. Vitest: **10 passed**. Playwright (Pixel 7 + Desktop Chrome, incl. full Phase 1 E2E flow and WCAG 2 A/AA axe checks): **18 passed**.

**Known issues / pending setup**
- The Supabase migration has not yet been applied to `https://cpxpuxansmynwgpzgxhp.supabase.co` because API keys / Supabase plugin access are not connected yet. Local `backend/.env` and `frontend/.env` are pre-filled with the project URL and ready for the keys.
- Sign-in currently uses Email OTP; phone/WhatsApp verification will be added once an SMS provider is selected.

**Next 3 tasks (Phase 2)**
1. Document parsers for `.docx` (`python-docx`) and `.pdf` (`pdfplumber`) extracting headings, paragraphs, tables, figures, and citations.
2. Per-chapter rubric YAMLs (draft wording for user review) and provider-agnostic `LLMClient` interface + first provider adapter + `FakeLLMClient`.
3. Postgres-backed background job queue, worker process, vetting reports + issues tables, and the Vetting Results screen.

---

## Phase 0: Scaffolding ✅ (approved), 2026-12-23
- Repo layout, FastAPI skeleton, SvelteKit PWA app shell, design tokens, CI workflow, docs.
