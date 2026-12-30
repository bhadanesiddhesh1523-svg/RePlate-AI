# RescueBite AI — Project Progress

> Last updated: 2026-12-25  
> Source of truth for phases & gates: [docs/ROADMAP.md](docs/ROADMAP.md)

## Summary

- **Completed Phases:** `0`, `1`, `1B`, `2`, `3`, `4`, `5`, `6`, `7`, `8`, `9`, `10` (all code & automated browser/API/security checks verified; see honest remaining human/infra items below)
- **Phase 11 (Local parts only — per user choice):** **DONE locally** (demo-only, localhost, production Next.js build, no deployment, no paid services, skipped R2/email/Sentry, kept in-memory rate limiting). Deployment & external providers remain **skipped by user choice**.
- **Live Local Servers Running & Verified (2026-12-25):**
  - **Frontend (production `npm run start`):** `http://localhost:3000`
    - `/demo` → `200` (interactive synthetic showcase covering Donor → NGO → Volunteer OTP handover → Admin night surface)
    - `/` → `200`
    - `/login` → `200` (strict CSP, 0 console violations)
    - `/dashboard?role=donor|ngo|volunteer|admin` → `200` (clean signed-out auth gate linking to `/demo` & `/login`)
    - `/styleguide` → `404` in production by design (`NODE_ENV === "production"` guard)
    - `/api/v1/demo/snapshot` proxy → `200` (`37 ms` cached)
  - **Backend (`backend/scripts/dev_server.py`, Windows `SelectorEventLoop`):** `http://127.0.0.1:8000`
    - `/api/v1/health` → `200`
    - `/api/v1/ready` → `200 {"database":"ok"}` (30s TTL cache; 35s dev timeout / 8s prod timeout)
    - `/api/v1/demo/snapshot` → `200` (read-only `DEMO`-only rows, 30s TTL cache, `404` in staging/production)
    - `/api/v1/docs` → `200`
- **Live External Services Verified (2026-12-25):**
  - Neon PostgreSQL migrated to `0001_initial_schema (head)` (`postgis=False`, Haversine distance used) and seeded with `DEMO` records (`4 orgs, 4 listings, 4 requests, 3 allocations, 1 delivery`).
  - Groq text (`openai/gpt-oss-20b`) verified live (`chat`, policy refusal, `listing_assist`).
  - Groq vision (`qwen/qwen3.8-27b`, Preview) verified live (`ai_used=True`, `vision_used=True`, `1765ms`, returned `null`/`unknown` on blank PNG without hallucinating).

---

## Completed in Phase 11 (Local Only) — 2026-12-25

- **DEMO seed data (`backend/scripts/seed_demo.py`):** Expanded and strictly typed with `_ListingSpec`; refuses to run outside `APP_ENV=development` + `ALLOW_DEMO_SEED=true`. Seeded Neon DB with `DEMO` donors (2), NGOs (2), volunteer (1), listings `RB-DEMO-101..104` with safety records, requests (4), allocations (3), and delivery with events (1).
- **Read-only DEMO snapshot API (`backend/app/api/v1/routes/demo.py`):** Added `GET /api/v1/demo/snapshot` — returns strictly `DEMO %` / `RB-DEMO-%` rows and `demo-%@demo.local` approved volunteer count, coarse `~1 km` coordinates, zero private addresses/phones/emails/OTPs/tokens, 30s in-memory TTL cache, and **blocked with `404 DEMO_DISABLED` in staging/production** (covered by automated test).
- **Interactive `/demo` workspace (`frontend/app/demo/page.tsx`, `frontend/features/demo/demo-workspace.tsx`):** Full browser-session walkthrough across Donor, NGO, Volunteer (OTP handover + `FoodJourney`), and Admin (`night` surface with `bg-bg` fix for full contrast), linked from `/`, `/login`, and `/dashboard` auth gate.
- **Navigation & dashboard wiring:** Fixed active sidebar tab IDs in `frontend/components/shell/nav-config.ts` (`org`, `active`, `schedule`) and added admin `tab === "incidents"` handling in `frontend/features/dashboards/role-dashboard-view.tsx`.
- **Production localhost CSP fix (`frontend/next.config.ts`):** Gated `upgrade-insecure-requests` and `Strict-Transport-Security` to HTTPS deployments (`NEXT_PUBLIC_APP_URL` starts with `https://`) so production `next start` on HTTP `localhost` loads scripts and API calls cleanly while keeping strict CSP (`object-src 'none'`, `frame-ancestors 'none'`, no `'unsafe-eval'` in prod, Google GSI + OSM tile allowlists).
- **`/api/v1/ready` hardening (`backend/app/api/v1/routes/health.py`):** Added 30s TTL cache (`17 ms` warm vs 25s+ cold timeout previously) and environment-aware timeout (`8s` staging/production, `35s` development/test to absorb Neon serverless cold starts).
- **Workflow & Playwright config fixes:** Fixed misplaced `CRON_SECRET`/`INPUT_JOB` env keys in `.github/workflows/cron.yml`; updated `frontend/playwright.config.ts` health probe URL from dev-only `/styleguide` to `/` so Playwright reuses the production server cleanly.
- **OpenAPI & TS types regenerated:** Exported `backend/openapi.json` and regenerated `frontend/types/api.ts`.

---

## Performance Timings — Before (dev server) vs After (production build + caching)

| Route / Endpoint | Before (`next dev` / uncached) | After (`next start` / cached) | Notes |
|---|---:|---:|---|
| `GET /` | `516 ms` (`167,515 B`) | `310 ms` (`100,829 B`) | -40% latency, -40% HTML bytes |
| `GET /login` | `95 ms` (`35,159 B`) | `66 ms` (`26,254 B`) | -31% latency, -25% HTML bytes |
| `GET /demo` | n/a (new) | `102 ms` (`66,063 B`) | New interactive 4-role DEMO route |
| `GET /dashboard?role=donor` | `118 ms` (`47,917 B`) | `73 ms` (`37,232 B`) | -38% latency |
| `GET /dashboard?role=ngo` | `108 ms` (`48,245 B`) | `68 ms` (`37,562 B`) | -37% latency |
| `GET /dashboard?role=volunteer` | `102 ms` (`47,842 B`) | `65 ms` (`37,158 B`) | -36% latency |
| `GET /dashboard?role=admin` | `200 ms` (`63,306 B`) | `64 ms` (`42,810 B`) | -68% latency |
| `GET :8000/api/v1/health` | `45 ms` | `41 ms` | No DB dependency |
| `GET :8000/api/v1/ready` (cold) | Timeout (`25,058 ms`) | `200` (`13,524 ms`) | Succeeds on Neon cold start |
| `GET :8000/api/v1/ready` (cached) | Timeout (`25,058 ms`) | `200` (`17 ms`) | 30s TTL cache |
| `GET :8000/api/v1/demo/snapshot` (uncached) | n/a (new) | `200` (`6,085 ms`) | Live Neon `DEMO` rows (6.7 KB) |
| `GET :3000/api/v1/demo/snapshot` (cached) | n/a (new) | `200` (`37 ms`) | Next.js proxy + 30s backend cache |

---

## Verification Results (2026-12-25)

| Check | Result |
|---|---|
| Backend `ruff check app scripts` | **PASS** (`All checks passed!`) |
| Backend `mypy app` | **PASS** (`Success: no issues found in 101 source files`) |
| Backend `pytest` (`test_security_phase10.py`, `test_production_readiness.py`) | **21 passed** (`4.40s`, incl. `/api/v1/demo/snapshot` `404` in staging/prod) |
| Backend `pytest` (`test_health.py`, incl. live Neon `/ready`) | **5 passed** (`28.76s`, `test_ready_endpoint` passed) |
| Backend earlier live Neon DB + 50-way concurrency + Phase 6–9 suite | **47/47 verified passing** (prior session run) |
| Live Groq text (`openai/gpt-oss-20b`) | **PASS** (`chat`, `refused`, `listing_assist`) |
| Live Groq vision (`qwen/qwen3.8-27b`) | **PASS** (`ai_used=True`, `vision_used=True`, `1765ms`) |
| Frontend `npm run lint` | **PASS** (`0` errors, `0` warnings) |
| Frontend `npm run typecheck` | **PASS** (`0` errors) |
| Frontend `npm run check:contrast` | **PASS** (`12/12` pairs) |
| Frontend `npm run build` | **PASS** (compiled in `2.7s`, all 8 pages built) |
| Frontend Playwright Chromium on production `next start` (`landing`, `shell`, `login-csp`, `demo`) | **12 passed** (`9.7s`, 375/768/1280, axe, CSP, EN/HI/MR, night surface) |
| Frontend Playwright `styleguide.spec.ts` (dev-only route) | Previously **3/3 passed** on `next dev` (`404` in production by design) |

---

## Skipped by Choice, Remaining Human Decisions & Honest Risks

1. **Deployment & paid infrastructure — skipped by user choice:** No hosting deployment, no Cloudflare R2/S3 object storage, no email provider (`in_app_only` mode), no Sentry error tracking, and in-memory single-instance rate limiting kept (no Redis).
2. **Google Sign-In manual setup required:** `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET` (`backend/.env`), and `NEXT_PUBLIC_GOOGLE_CLIENT_ID` (`frontend/.env`) are still `replace_me` placeholders — live browser Google login cannot be completed until configured. Real authentication security was **not** weakened; `/demo` is a separate synthetic, read-only/session-only showcase.
3. **Antivirus / malware scanning & object storage:** `verify-upload` validates magic bytes, MIME, size, and active markup in Python, but live bucket fetching & ClamAV scanning are skipped without storage infra.
4. **FSSAI / Legal / DPDP review — NOT COMPLETE:** Must be signed off by qualified human reviewers using [docs/LEGAL_FSSAI_REVIEW_CHECKLIST.md](docs/LEGAL_FSSAI_REVIEW_CHECKLIST.md) before any real Nashik pilot.
5. **Neon serverless cold start:** First uncached DB call after idle sleep can take `13–32s` (subsequent warm queries ~`1.7–1.9s`; cached `/ready` `17 ms`, cached `/demo/snapshot` `37 ms`).
6. **Groq `listing_assist` token budget:** `max_tokens=450` is tight for `openai/gpt-oss-20b` reasoning tokens on long/adversarial notes (safely triggers offline fallback).
7. **Historical synthetic test rows in Neon:** Use a clean Neon branch or reset before any real pilot (`audit_logs` is append-only).
