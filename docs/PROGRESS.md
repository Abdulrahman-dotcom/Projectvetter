# Progress

## Phase 2: Document parsing, vetting engine & results screen ✅ (awaiting approval), 2026-12-24

**Done**
- **Supabase Phase 2 migration** (`supabase/migrations/20261224000002_phase2_vetting.sql`):
  - `vetting_reports`, `issues`, and `jobs` tables with RLS policies.
  - `claim_next_job()` Postgres function using `FOR UPDATE SKIP LOCKED` for background workers.
- **Document parsing** (`backend/app/services/parsing/`):
  - `.docx` (`python-docx`) and `.pdf` (`pdfplumber`) parsers extracting headings, paragraphs, tables, figure captions, in-text citations, word count, and normalised text hash.
  - Honest handling of scanned, empty, or malformed PDFs without crashing or wasting LLM tokens.
- **Rubrics & LLM layer** (`backend/app/rubrics/`, `backend/app/llm/`):
  - 5 data-driven YAML rubrics (`intro`, `lit_review`, `method`, `results`, `conclusion`) tailored to Nigerian final-year projects, validated so weights sum to 100.
  - Provider-agnostic `LLMClient` protocol with `GeminiLLMClient` (structured JSON output, retry with exponential backoff, 1 repair retry on schema mismatch) and deterministic `FakeLLMClient` for offline dev/tests.
- **Vetting engine & job queue** (`backend/app/services/vetting/`, `backend/app/jobs/`):
  - Strict coaching prompt (never invents citations/facts, coaches rather than ghostwriting, honest when text is too short).
  - Length-budget chunking, per-user caching by extracted text hash, and automatic Ready status using `app_config.ready_score_threshold` (75%, never hard-coded).
  - Idempotent job queue (`idempotency_key`, exponential retry backoff) wired into chapter uploads (`POST /chapters/{id}/versions` returns `job_id`).
  - Endpoints: `GET /chapters/{id}/report`, `GET /versions/{id}/report`, `GET /jobs/{id}`, `POST /chapters/{id}/mark-ready` (requires explicit confirmation when below threshold).
- **Frontend Vetting Results screen** (`frontend/src/routes/chapters/[id]/results/+page.svelte`):
  - Upload screen polls job status and transitions straight to Results when Dr. AI finishes.
  - Overall score, threshold indicator, plain-language summary, severity filter tabs (`All / Critical / Major / Minor`), concrete "How to fix this" boxes, rubric breakdown bars, and manual "Mark ready anyway" confirmation warning.

**Test results (run 2026-12-24)**
- Backend pytest: **27 passed** (parsers, all 5 rubrics, honesty guardrail, job queue idempotency & retries, upload → vet → report → cache → mark-ready, cross-user isolation). ruff check & format: clean. mypy strict: 0 issues across 39 source files.
- Frontend: eslint + token check: clean. svelte-check: 0 errors, 0 warnings. Vitest: **11 passed**. Playwright (Pixel 7 + Desktop Chrome, incl. Phase 1 + Phase 2 E2E flows & WCAG 2 A/AA axe checks): **20 passed**.

**Next 3 tasks (Phase 3)**
1. Re-upload comparison engine (`improved`, `still_open`, `new` issues between versions) and version switcher on the Results screen.
2. `coach_messages` Supabase migration + RLS + Dr. AI Coach backend (contextual to chapter + latest report, coaching guardrails, streaming SSE).
3. Dr. AI Coach chat screen (`/coach`) with chapter selector, suggested prompts, and tests.

---

## Phase 1: Auth, profiles, project setup, chapters & secure upload ✅ (approved), 2026-12-24
## Phase 0: Scaffolding ✅ (approved), 2026-12-23
