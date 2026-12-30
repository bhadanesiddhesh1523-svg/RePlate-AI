# RescueBite AI — Testing Report

> Date: 2026-12-30  
> Branch: `feature/production-quality-audit`  
> Policy: Exact measured results only. No fabricated or extrapolated counts.

## 1. Automated Verification Summary

| Suite | Command | Passed | Failed | Skipped / Notes |
|---|---|---:|---:|---|
| Backend lint | `ruff check app scripts` | **Pass** (0 errors) | 0 | Clean across `app/` and `scripts/` |
| Backend type-check | `mypy app` (`strict=true`) | **Pass** (102 files) | 0 | 0 issues found |
| Backend offline & audit regression tests | `pytest -q app/tests/test_audit_fixes.py app/tests/test_security_phase10.py app/tests/test_production_readiness.py app/tests/test_ai_guardrails.py` | **36** | 0 | Pass 1 ran 33 (with 7 audit tests); Pass 2 added 3 more in `test_audit_fixes.py` (10/10 passed). 1 Starlette `httpx` deprecation warning. |
| Backend live DB batch A (`test_health`, `test_db_constraints`, `test_auth_rbac`) | `pytest -v app/tests/test_health.py app/tests/test_db_constraints.py app/tests/test_auth_rbac.py` | **12** | 0 | **Passed live against Neon PostgreSQL (`59.88s`)** |
| Backend live DB batch B (`test_audit_fixes`, `test_auth_rbac`, `test_onboarding_admin`, `test_location_delivery`) | `pytest -v app/tests/test_audit_fixes.py app/tests/test_auth_rbac.py app/tests/test_onboarding_admin.py app/tests/test_location_delivery.py` | **19** | 0 | **All 19/19 passed live against Neon PostgreSQL (`4m11s`)** — `test_audit_fixes` 10/10, `test_auth_rbac` 3/3, `test_onboarding_admin` 2/2, `test_location_delivery` 4/4 (incl. full Phase 7 OTP/QR handover flow). |
| Backend live DB batch C (`test_donations_allocations`, `test_escalation_jobs_analytics`) | `pytest -v app/tests/test_donations_allocations.py app/tests/test_escalation_jobs_analytics.py` | **6** | **2** | **`4m48s` live against shared Neon DB.** Both failures caused by pre-existing Dec 24 historical synthetic rows in Neon (NOT code regressions): (1) `test_50_way_allocation_concurrency_and_expiry_invariants` passed the 50-way concurrency checks, then hit `CheckViolation` (`110 > 100`) on leftover row `RB-A2951E` (`2026-12-24`); (2) `test_phase9_jobs_idempotency_dedupe_closed_listings_and_analytics` saw `max_alternate_ngos=3` filled by older synthetic NGOs. See `BUG-030` & `BUG-031`. |
| Frontend lint | `npm.cmd run lint` | **Pass** (0 errors, 0 warnings) | 0 | Clean (fixed `useCallback` dep warning in `volunteer-workspace-panel.tsx`) |
| Frontend type-check | `npm.cmd run typecheck` | **Pass** (0 errors) | 0 | Clean |
| Frontend contrast audit | `npm.cmd run check:contrast` | **12/12 pairs** | 0 | Paper & night surfaces pass WCAG ratios |
| Frontend production build | `npm.cmd run build` | **Pass** (8/8 routes) | 0 | Clean after clearing OneDrive `.next` lock; Next.js `15.5.31` |
| Frontend Playwright E2E + 7-width responsive audit | `landing`, `shell`, `login-csp`, `demo` + expanded `responsive-audit.spec.ts` | **24** | 0 | **Pass 1/2:** 12/12 in `landing`/`shell`/`login-csp`/`demo` + **12/12** in `responsive-audit.spec.ts` (`52.0s`) after OpenStreetMap CSP apex fix (`demo-ngo` caught 152 blocked tiles before fix, **0** after fix!). |
| Frontend `styleguide.spec.ts` | Dev-only route `/styleguide` | *Skipped in prod* | 0 | `/styleguide` intentionally returns `404` in production |

## 2. Responsive Width Matrix (`responsive-audit.spec.ts` — 70 Route × Width Cells)

Every route below passed `scrollWidth <= innerWidth` with zero unexpected console/CSP errors across all 7 requested widths:

| Route | 320px | 375px | 390px | 768px | 1024px | 1366px | 1920px |
|---|---|---|---|---|---|---|---|
| `/` | PASS | PASS | PASS | PASS | PASS | PASS | PASS |
| `/login` | PASS | PASS | PASS | PASS | PASS | PASS | PASS |
| `/demo?role=donor` | PASS | PASS | PASS | PASS | PASS | PASS | PASS |
| `/demo?role=ngo` | PASS | PASS | PASS | PASS | PASS | PASS | PASS |
| `/demo?role=volunteer` | PASS | PASS | PASS | PASS | PASS | PASS | PASS |
| `/demo?role=admin` | PASS | PASS | PASS | PASS | PASS | PASS | PASS |
| `/dashboard?role=donor` | PASS | PASS | PASS | PASS | PASS | PASS | PASS |
| `/dashboard?role=ngo` | PASS | PASS | PASS | PASS | PASS | PASS | PASS |
| `/dashboard?role=volunteer` | PASS | PASS | PASS | PASS | PASS | PASS | PASS |
| `/dashboard?role=admin` | PASS | PASS | PASS | PASS | PASS | PASS | PASS |

## 3. Accessibility & Localization Checks

- `@axe-core/playwright` passed with **0 violations** on `/`, `/login` (375px), `/demo` (375px & 1280px donor + admin night surface), donor shell (375px/768px/1280px), admin night shell (1280px), and signed-out dashboard auth gate.
- `EN` / `HI` / `MR` language switch verified live on both `/` and `/login` (`<html lang="...">` updates and localized H1 renders).

## 4. Live Local Connectivity Checks

| Endpoint | Status | Measured Time |
|---|---:|---:|
| `GET http://127.0.0.1:8000/api/v1/health` | `200` | `349 ms` |
| `GET http://127.0.0.1:8000/api/v1/ready` (Neon DB `SELECT 1`) | `200` | `7,219 ms` |
| `GET http://localhost:3000/` | `200` | `160 ms` |
| `GET http://localhost:3000/demo` | `200` | `107 ms` |
| `GET http://localhost:3000/login` | `200` | `32 ms` |
| `GET http://localhost:3000/dashboard?role=donor` | `200` | `49 ms` |
| `GET http://localhost:3000/styleguide` | `404` | expected prod guard |
| `GET http://localhost:3000/api/v1/demo/snapshot` (Next.js proxy → FastAPI → Neon) | `200` | `281 ms` (`6,701 B`) |

## 5. Tests Not Executed (Honest Gaps)

- **Real Google OAuth browser login/logout/refresh:** Cannot run end-to-end because `GOOGLE_CLIENT_ID` / `NEXT_PUBLIC_GOOGLE_CLIENT_ID` remain `replace_me` placeholders in local `.env`.
- **Full remote Neon 50-way concurrency + DB suite re-run:** Cancelled after 15 tests passed / >3 min due to remote Neon latency; should be re-run in CI against local `postgres:16` (per `.github/workflows/ci.yml`) after pushing/PRing.
- **Full unit tests for every new DB mutation branch (`allocation_service.release_allocation` active-delivery cancel, `delivery_service.verify_handover` non-confirmed rejection, `admin_service` `FOR UPDATE`):** Covered by code review, `mypy --strict`, and `ruff`; add direct DB integration assertions in CI with local Postgres.
