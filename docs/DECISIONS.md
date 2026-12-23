# Decisions

| Date | Decision | Why |
|---|---|---|
| 2026-12-23 | Separate repo `projectvetter/` next to `formatly/` | Brief: Formatly stays a separate service, called over HTTP |
| 2026-12-23 | SvelteKit SPA (`adapter-static`) + plain CSS tokens | Small JS bundle for mid-range Android phones on slow networks; static deploy |
| 2026-12-23 | Frontend talks only to FastAPI (Supabase directly only for sign-in) | Keeps entitlement checks in one place; RLS as second layer |
| 2026-12-23 | Postgres-backed job queue (no Redis) | Fewer moving parts and lower cost; `SKIP LOCKED` is enough at this scale |
| 2026-12-23 | Inline SVG icons, no icon library | Bundle size |
| 2026-12-23 | Colour lint via `scripts/check-tokens.mjs` | Enforces "no hard-coded colours" without adding stylelint |
| 2026-12-23 | Service worker caches the app shell only, never API responses | Student documents and reports are sensitive |
