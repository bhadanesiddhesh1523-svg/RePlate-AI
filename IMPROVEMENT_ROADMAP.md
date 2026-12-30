# RescueBite AI — Improvement Roadmap

> Date: 2026-12-30  
> Guiding principle: Preserve the working RescueBite architecture and "Dispatch Desk" identity; fix real bugs, security gaps, UX rough edges, and test gaps incrementally with small reviewable commits.

## Priority 1 — Immediate (This Audit Branch: `feature/production-quality-audit`)

1. **Git Hygiene & Baseline**
   - Ignore `frontend/test-results/` and `frontend/playwright-report/`.
   - Remove stray `backend/app/api/v1/routes/demo-workspace.tsx`.
   - Create clean baseline commit on `main` (zero secrets/logs/build outputs), then branch `feature/production-quality-audit`.
2. **Security Hardening**
   - Fix `X-Forwarded-For` spoofing via explicit `TRUST_PROXY_HEADERS` (default `False`).
   - Bound memory growth in both rate limiters (`rate_limit.py` and `ai/rate_limit.py`).
   - Disable Swagger UI / OpenAPI exposure when `APP_ENV == "production"`.
   - Add `Origin` allowlist check on `POST /auth/google`.
3. **Database, API & Business-Logic Integrity**
   - Fix `donation_repo.py` cursor pagination sort/filter mismatch + escape LIKE wildcards.
   - Fix `geo_service.py` blocking sync I/O (`asyncio.to_thread` + lock + bounded cache + clean `502` error).
   - Fix `allocation_service.py` orphan delivery handling when releasing a `confirmed` allocation.
   - Fix `delivery_service.py` pickup handover check when allocation is not `confirmed`, idempotency hash (`has_qr`), `cancel_or_fail_delivery` address reveal, and N+1 query batching in `list_deliveries`.
   - Add `FOR UPDATE` row lock on admin org/volunteer transitions (`admin_service.py`).
   - Reject whitespace-only `display_name` on `PATCH /me` and normalize blank optional strings to `None`.
   - Enrich org update audit log fields.
4. **Frontend Architecture, UI/UX & Localization**
   - Introduce typed `ApiError` with `.status`/`.code` and fix `DashboardAuthGate` classification.
   - Fix misleading `MatchReasons` bar width (`w.pct * 2.5%` → `w.pct%`).
   - Remove raw `surface=night` debug text and hardcoded `0 kg` ledger on Admin dashboard.
   - Reduce redundant nested hard borders on the landing page while keeping the Dispatch Desk identity.
   - Localize `"Try demo"` CTA and `/login` page copy across `en`, `hi`, `mr`; add `LanguageSwitch` to `/login`.
   - Return keyboard focus to toggle button when closing tablet drawer in `AppShell`.
5. **Comprehensive Verification**
   - Add backend unit/security/regression tests for every bug & security fix above.
   - Add Playwright responsive audit across all 7 widths (`320`, `375`, `390`, `768`, `1024`, `1366`, `1920`) covering `/`, `/demo`, `/login`, and `/dashboard?role=donor|ngo|volunteer|admin`.
   - Re-run all backend & frontend checks, build, and live verification.

## Priority 2 — Before Real Pilot Launch (Requires Human/Infra Input)

1. **Google OAuth Credentials:** Configure real Web OAuth 2.0 Client ID in `backend/.env` and `frontend/.env`, and verify real browser login/refresh/logout end-to-end.
2. **Next.js / PostCSS Major Upgrade:** Plan tested upgrade from `next@15.x` to `next@16.x` (resolves `npm audit` PostCSS advisories; breaking change requires dedicated branch and full regression pass).
3. **Production Secrets & Hosting:** Generate strong CSPRNG keys (`>= 32 chars`) for `APP_SECRET_KEY`, `JWT_SIGNING_KEY`, `OTP_HMAC_KEY`, `CRON_SECRET`; configure HTTPS origins; provision clean production Neon branch (no synthetic test rows).
4. **External Providers:** Provision Cloudflare R2/S3 + ClamAV scanning for real document/photo uploads, email provider for notifications, Sentry for error tracking, and Redis if scaling beyond one backend instance.
5. **Analytics Unit Separation:** Add per-unit ledger breakdown (`kg`, `boxes`, `portions`, etc.) in `ImpactAnalyticsResponse` and `/demo` ledger UI so mixed units are never summed blindly.
6. **Legal / Compliance Sign-off:** Complete `docs/LEGAL_FSSAI_REVIEW_CHECKLIST.md` with qualified reviewers; native speaker review for Hindi (`hi.json`) and Marathi (`mr.json`).

## Priority 3 — Post-Pilot Enhancements

- Nonce-based CSP removing `'unsafe-inline'` from `script-src`.
- Real QR code rendering (`HandoverStub`) instead of static placeholder icon on live handover stubs.
- GitHub Actions CI: switch `npm install` to `npm ci`, include `feature/**` branches if desired, and add Playwright E2E job.
- Move `RescueBiteMark` SVG into a shared component (currently duplicated in `app/page.tsx` and `app-shell.tsx`).
