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

## 3. Test & Verification Results

See [TESTING_REPORT.md](TESTING_REPORT.md) for full matrices:
- Backend: `ruff` **0 errors**, `mypy --strict` **0 issues in 102 files**, offline/audit `pytest` **33 passed, 0 failed**.
- Frontend: `eslint` **0 errors**, `tsc --noEmit` **0 errors**, contrast **12/12 PASS**, `next build` **8/8 routes built (`2.7s`)**, Playwright **19 passed, 0 failed (`26.2s`)** across all 7 widths with **0 axe violations** and **0 unexpected console errors**.
- Live local verification: `/api/v1/health` `200`, `/api/v1/ready` `200` (Neon DB OK), `/`, `/demo`, `/login`, `/dashboard?role=donor` `200`, `/styleguide` `404` (prod guard), `/api/v1/demo/snapshot` proxy `200` (`281ms`).

## 4. Remaining Issues & Known Limitations

1. **Not yet production-ready for real pilot launch** until the items below are completed by human owners:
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
