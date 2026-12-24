# Progress

## Phase 3: Re-upload version comparison & Dr. AI coach chat ✅ (awaiting approval), 2026-12-24

**Done**
- **Supabase Phase 3 migration** (`supabase/migrations/20261224000003_phase3_coach.sql`):
  - `coach_messages` table with `user_id = auth.uid()` RLS policies.
- **Version comparison engine** (`backend/app/services/vetting/comparison.py`):
  - Automatically compares every re-uploaded chapter version against the previous report: computes `score_delta`, `improved` (resolved issues + rubric score gains ≥ 5 pts), `still_open`, and `new_issues`.
  - Stored in `vetting_reports.comparison` and displayed as a "Changes since Version X" card on the Results screen.
- **Dr. AI Coach backend** (`backend/app/services/coach.py`, `backend/app/api/coach.py`):
  - Added `generate_text()` to the provider-agnostic `LLMClient` protocol (`GeminiLLMClient` and `FakeLLMClient`).
  - Contextual system prompt built from project topic, department, chapter status, latest score, and open issues, with history bounded to the last 12 messages for cost control.
  - Coaching guardrails: politely refuses ghostwriting requests ("write/rewrite my whole chapter") and guides the student to fix issues in their own words.
  - Endpoints: `GET /api/v1/coach/threads/{chapter_id}` (history + tailored starter prompts) and `POST /api/v1/coach/threads/{chapter_id}/messages`, with cross-user isolation enforced.
- **Frontend UI**:
  - Updated Vetting Results screen (`frontend/src/routes/chapters/[id]/results/+page.svelte`) with the version comparison card.
  - Built Dr. AI Coach chat screen (`frontend/src/routes/coach/+page.svelte`) with chapter selector, context bar (score + open issues + link to report), suggested starter chips, accessible `role="log"` conversation view, and mobile-friendly composer.

**Test results (run 2026-12-24)**
- Backend pytest: **30 passed** (re-upload version comparison, ghostwriting guardrail, contextual coach chat, cross-user isolation, plus all Phase 0–2 suites). ruff check & format: clean. mypy strict: 0 issues across 43 source files.
- Frontend: eslint + token check: clean. svelte-check: 0 errors, 0 warnings. Vitest: **11 passed**. Playwright (Pixel 7 + Desktop Chrome, incl. Phase 1–3 E2E flows & WCAG 2 A/AA axe checks): **22 passed**.

**Next 3 tasks (Phase 4)**
1. Supabase migration + seed for `plans`, `plan_limits`, `entitlements`, `usage_events`, `payments`, `codes`, `code_redemptions`.
2. Centralised `can_user_do(user, action)` entitlement service with fair-use caps, free-launch date switch, founding student discount, and Paystack checkout + HMAC-SHA512 webhook.
3. Plans & payment screen (`/plans`, hidden while `payments_enabled = false`), free-launch banner + 2-week countdown, "Included free during launch" badge on Results, and tests.

---

## Phase 2: Document parsing, vetting engine & results screen ✅ (approved), 2026-12-24
## Phase 1: Auth, profiles, project setup, chapters & secure upload ✅ (approved), 2026-12-24
## Phase 0: Scaffolding ✅ (approved), 2026-12-23
