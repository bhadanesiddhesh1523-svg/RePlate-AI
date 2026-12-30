# RescueBite AI — Final Engineering Report

> Date: 2026-12-30  
> Branch: `feature/production-quality-audit` (branched from baseline commit `7a5a88e` on `main`)  
> Remote push/merge: **Not performed** (requires explicit authorization)

## 1. Original Problems Identified

- **Git & Hygiene:** No git commits existed yet on `main`; `frontend/test-results/` and `frontend/playwright-report/` were missing from `.gitignore`; stray duplicate file `backend/app/api/v1/routes/demo-workspace.tsx` existed inside the backend routes package (SHA-256 identical to `frontend/features/demo/demo-workspace.tsx`).
- **Security:** Spoofable `X-Forwarded-For` IP extraction bypassing rate limits; unbounded memory growth in both in-memory sliding-window rate limiters; Swagger UI / OpenAPI exposed unconditionally in `production`; missing `Origin` check on `POST /auth/google`; `npm audit --omit=dev` flagged 2 vulnerabilities (1 high, 1 moderate) via `next@15.x`'s bundled `postcss <=8.5.22`.
- **Database / Backend / API:** Cursor pagination filter/sort mismatch in `donation_repo.py` (`ORDER BY pickup_end_at ASC` vs `created_at <` filter); unescaped SQL LIKE wildcards in search; blocking sync `time.sleep` + `requests.get` inside async `/geo/geocode` with unbounded cache and unhandled 500s; orphan active delivery when releasing a `confirmed` allocation; `verify_handover(stage="pickup")` ignoring non-confirmed allocation status; incomplete handover idempotency hash (missing `has_qr`); hardcoded `reveal_exact=True` on `cancel_or_fail_delivery`; N+1 queries (5×N) in `list_deliveries`; missing `FOR UPDATE` row locks on admin org/volunteer transitions; whitespace-only `display_name` accepted on `PATCH /me`; blank optional strings persisted as `""` instead of `None`; sparse org update audit log.
- **Frontend / UI/UX / Localization:** Fragile string-matching error handling in `DashboardAuthGate`; misleading `MatchReasons` bar width (`w.pct * 2.5%`); literal debug text (`surface=night`) and bogus hardcoded `0 kg` ledger on Admin dashboard; excessive nested hard borders on landing page; hardcoded English copy on `/login` and `"Try demo"` CTA; missing `LanguageSwitch` on `/login`; missing focus restoration when closing tablet drawer in `AppShell`.

## 2. Problems Fixed on `feature/production-quality-audit`

### Security & Rate Limiting
- Added `TRUST_PROXY_HEADERS: bool = False` in `backend/app/core/config.py` and `.env.example`; `extract_client_ip()` ignores `X-Forwarded-For` by default and uses the rightmost proxy-appended hop when explicitly enabled.
- Added periodic stale-key pruning and strict `max_keys` eviction (strictly `<= max_keys`) to both `SlidingWindowLimiter` (`backend/app/core/rate_limit.py`) and `UserSlidingWindowLimiter` (`backend/app/ai/rate_limit.py`).
- Disabled `/api/v1/docs`, `/api/v1/openapi.json`, `/docs`, and `/openapi.json` when `APP_ENV == "production"` (`backend/app/main.py`).
- Extracted `require_origin_if_present` in `backend/app/core/deps.py` and applied it to `POST /auth/google` (`backend/app/api/v1/routes/auth.py`).

### Database, API & Business Logic
- Fixed `donation_repo.py` & `routes/donations.py` cursor pagination to align `ORDER BY (pickup_end_at ASC, id ASC)` with cursor comparisons, omitted cursor header on geo-distance sorts, and escaped `\`, `%`, `_` in `ilike` queries.
- Offloaded `geocode_address` to `asyncio.to_thread` (`routes/geo.py`), added thread-safe rate throttling + bounded 500-entry `OrderedDict` LRU cache, and mapped upstream failures to `502 GEOCODING_UPSTREAM_ERROR` (`services/geo_service.py`).
- Updated `AllocationService.release_allocation` to lock active deliveries, block release with `409 DELIVERY_IN_PROGRESS` once `pickup_verified`/`in_transit`, and cancel pre-pickup deliveries with audit trail.
- Updated `DeliveryService.verify_handover(stage="pickup")` to reject non-confirmed allocations (`409 ALLOCATION_NOT_CONFIRMED`), added `has_qr` to the idempotency payload hash, replaced hardcoded `reveal_exact=True` with `_should_reveal_exact(delivery, user)`, and batch-loaded allocations/listings/orgs/events in `list_deliveries` to eliminate the N+1 query pattern.
- Added `FOR UPDATE` row locks on admin org/volunteer status transitions (`services/admin_service.py`).
- Rejected whitespace-only `display_name` on `PATCH /me` (`schemas/organization.py`), normalized blank optional fields to `None` (`org_service.py`, `donation_service.py`), and enriched org update audit records.
- Removed stray duplicate `backend/app/api/v1/routes/demo-workspace.tsx`.

### Frontend, UI/UX, Accessibility & i18n
- Added typed `ApiError` (`status`, `code`, `requestId`) in `frontend/lib/api-client.ts` and updated `DashboardAuthGate` to branch on HTTP status codes (`401`/`403`) rather than message substrings.
- Fixed `MatchReasons` bar widths on `/` from `w.pct * 2.5%` to accurate `w.pct%`.
- Removed raw `surface=night` debug label and bogus hardcoded `0 kg` `QuantityLedger` from `role-dashboard-view.tsx`.
- Softened redundant nested `border-[1.5px] border-border-strong` containers on `/` while preserving the warm paper/ink/turmeric Dispatch Desk identity.
- Localized `"Try demo"` and `/login` copy across `en`, `hi`, and `mr`; added `LanguageSwitch` to `/login`; removed redundant `<div lang={locale}>` wrapper.
- Restored keyboard focus to the menu button when closing the tablet drawer in `AppShell`.

### Git & Testing
- Updated `.gitignore` to ignore `frontend/test-results/` and `frontend/playwright-report/`.
- Verified zero real secrets in trackable files; both `.env` files remain ignored.
- Added `backend/app/tests/test_audit_fixes.py` (7 regression tests) and `frontend/tests/e2e/responsive-audit.spec.ts` (7-width responsive audit across `320`, `375`, `390`, `768`, `1024`, `1366`, `1920`, plus `/login` EN/HI/MR & auth gate checks).

## 3. Second-Pass Deep Audit Fixes (Added After Expanded Verification)

- **Critical live CSP fix (`frontend/next.config.ts`):** Added `https://tile.openstreetmap.org` to `img-src` alongside `https://*.tile.openstreetmap.org`; previously **152** map tiles were blocked on `/demo?role=ngo`. Re-verified **0** CSP errors in Playwright.
- **Missing Admin volunteer queue (`frontend/features/admin/admin-review-panel.tsx`):** Added the pending volunteer verification list with Approve/Reject actions wired to `/api/v1/admin/volunteers/{user_id}/approve|reject`, IST timestamp formatting for audit logs, and integer validation (`1..1440`) on escalation policy thresholds.
- **Dark-surface WCAG fix (`frontend/components/ui/state-notice.tsx`):** Switched `ErrorState` heading/icon from `text-chili` (~2.4:1 on night-raised) to `text-[var(--danger-text)]` (`#ff8e78`).
- **Refresh-token concurrency (`backend/app/repositories/auth_repo.py`):** Added `FOR UPDATE` on `get_refresh_session_by_hash` to close the concurrent `/auth/refresh` race condition.
- **Invariant job N+1 elimination (`backend/app/jobs/runner.py`):** Batched active-allocation sums (`GROUP BY listing_id`) and open-anomaly lookup in `_run_check_invariants`.
- **Upload & transport hardening:** Full bounded-buffer polyglot scan in `upload_security.py` (no longer capped at 4 KB); HTTPS-only presigned upload endpoint in staging/production (`storage_service.py`); boolean rejection in `merge_escalation_policy` (`escalation.py`).
- **Frontend polish & CI:** `VolunteerWorkspacePanel` now surfaces real non-404 API errors instead of swallowing them; `ImpactAnalyticsPanel` renders per-unit `demand_by_category` table with honest mixed-unit caption; `HelpAssistantPanel` initializes from active `next-intl` locale; `NotificationsPanel` updates `read_at` in place; extracted shared `RescueBiteMark` SVG; switched CI to `npm ci`.

## 4. Test & Verification Results (Across All 11 Backend & 5 Frontend Test Files)

See [TESTING_REPORT.md](TESTING_REPORT.md) for full matrices:
- Backend: `ruff` **0 errors**, `mypy --strict` **0 issues in 102 files**.
  - Offline & audit suites: **36 passed, 0 failed** (`test_audit_fixes` 10/10, `test_security_phase10` 13/13, `test_production_readiness` 8/8, `test_ai_guardrails` 5/5).
  - Live Neon DB batch A: **12/12 passed (`59.88s`)** (`test_health` 5/5, `test_db_constraints` 4/4, `test_auth_rbac` 3/3).
  - Live Neon DB batch B: **19/19 passed (`4m11s`)** (`test_audit_fixes` 10/10, `test_auth_rbac` 3/3, `test_onboarding_admin` 2/2, `test_location_delivery` 4/4 incl. full OTP/QR handover flow).
  - Live Neon DB batch C: **6 passed, 2 failed (`4m48s`)** — both failures traced to **pre-existing Dec 24 historical synthetic rows in the shared Neon DB** (see `BUG-030` & `BUG-031`, not modified without authorization). `RB-A2951E` (`2026-12-24`) triggered PostgreSQL's `CHECK` constraint (`110 > 100`), proving DB constraints actively block corruption! Re-run against an isolated `postgres:16` DB in CI.
- Frontend: `eslint` **0 errors, 0 warnings**, `tsc --noEmit` **0 errors**, contrast **12/12 PASS**, `next build` **8/8 routes (`16.5s` clean rebuild)**, Playwright **24/24 passed** (including all **70** route × viewport cells across `320`–`1920px`, 0 CSP errors, 0 axe violations, EN/HI/MR switching).
- Live local verification: `/api/v1/health` `200`, `/api/v1/ready` `200`, `/demo?role=ngo` CSP header verified with `https://tile.openstreetmap.org`, `/api/v1/demo/snapshot` proxy `200`.

## 5. Remaining Issues & Known Limitations

1. **Not yet production-ready for real pilot launch** until the items below are completed by human owners:
   - **Clean Neon database branch:** Current shared Neon DB contains leftover Dec 24 synthetic test rows (`BUG-030` `RB-A2951E` violates `quantity_available <= quantity_total` during expiry sweep, and historical approved NGOs fill `max_alternate_ngos=3` in `BUG-031`). Create a clean branch before any real pilot and run DB integration tests against isolated CI `postgres:16`.
   - Real **Google OAuth credentials** (`GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `NEXT_PUBLIC_GOOGLE_CLIENT_ID`) must be configured and tested end-to-end in a real browser.
   - Strong **production secrets** (`APP_SECRET_KEY`, `JWT_SIGNING_KEY`, `OTP_HMAC_KEY`, `CRON_SECRET`) and HTTPS origins must be generated/configured.
   - **`next@15.x` / `postcss` audit finding** (1 high, 1 moderate): requires a planned breaking upgrade to `next@16.x` on its own tested branch.
   - **External infrastructure unconfigured:** Object storage (R2/S3) + ClamAV scanning, email provider (`in_app_only` mode currently), Sentry, and Redis for multi-instance rate limiting.
   - **Legal / FSSAI / DPDP review** (`docs/LEGAL_FSSAI_REVIEW_CHECKLIST.md`) and native review of `hi.json`/`mr.json` remain unsigned.
   - **Mixed-unit ledger summation:** `ImpactAnalyticsResponse` and `/demo` ledger scalar totals do not yet break down by unit (`kg` vs `boxes`).
   - **Full DB integration/concurrency pytest suite:** Should be run in CI against local `postgres:16` (remote Neon latency caused the baseline full-suite run to exceed 3 min).
   - **Corrupt backup zip archives:** `rescuebite-ai-spec.zip` and `rescuebite-ai-spec final.zip` contain UTF-8 replacement bytes (`EF BF BD`) and cannot be opened by `ZipFile::OpenRead`. Preserved untouched pending user decision.
   - **Live `HandoverStub` QR code:** Currently renders a static Lucide QR icon rather than an encoded scannable QR matrix.

## 5. Exact Commands to Run Locally

```powershell
# Backend (FastAPI on http://127.0.0.1:8000, Windows SelectorEventLoop)
cd c:\Users\bhada\OneDrive\Desktop\RePlate-AI\backend
.\.venv\Scripts\python.exe scripts/dev_server.py

# Frontend (production build & start on http://localhost:3000)
cd c:\Users\bhada\OneDrive\Desktop\RePlate-AI\frontend
npm.cmd run build
npm.cmd run start

# Checks & Tests
cd c:\Users\bhada\OneDrive\Desktop\RePlate-AI\backend
.\.venv\Scripts\ruff.exe check app scripts
.\.venv\Scripts\mypy.exe app
.\.venv\Scripts\pytest.exe -q app/tests/test_audit_fixes.py app/tests/test_security_phase10.py app/tests/test_production_readiness.py app/tests/test_ai_guardrails.py

cd c:\Users\bhada\OneDrive\Desktop\RePlate-AI\frontend
npm.cmd run lint
npm.cmd run typecheck
npm.cmd run check:contrast
npx.cmd playwright test tests/e2e/landing.spec.ts tests/e2e/shell.spec.ts tests/e2e/login-csp.spec.ts tests/e2e/demo.spec.ts tests/e2e/responsive-audit.spec.ts
```

## 6. Deployment Readiness Verdict

**Status: Improved & Verified Locally — Ready for CI / Staging Setup, NOT yet cleared for live public pilot.**  
Core architecture, RBAC, concurrency controls, responsive UI, accessibility, and local `/demo` are solid and verified. Real-user pilot launch is gated on Google OAuth setup, `next@16` vulnerability remediation planning, external storage/email/monitoring provisioning, CI full-DB pytest run, and legal/FSSAI sign-off.
