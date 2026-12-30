# RescueBite AI — Security Audit (Phase 0)

> Date: 2026-12-30  
> Scope: Authentication, Authorization/RBAC, CSRF, CORS, Rate Limiting, Input Validation, Data Leakage, Secrets, Dependencies, Headers/CSP

## 1. Findings Summary

| ID | Severity | Area | Finding | Status |
|---|---|---|---|---|
| SEC-001 | **High** | Rate Limiting (`backend/app/core/rate_limit.py:78-86`) | **Spoofable `X-Forwarded-For` bypass:** `extract_client_ip()` blindly trusts the leftmost client-supplied `X-Forwarded-For` IP even when not behind a trusted proxy, allowing attackers to bypass auth (10/min) and API (120/min) limits by rotating the header. | **To fix** (`TRUST_PROXY_HEADERS=False` default) |
| SEC-002 | **High** | DoS / Memory (`backend/app/core/rate_limit.py`, `backend/app/ai/rate_limit.py`) | **Unbounded in-memory rate-limit map:** Expired/empty key buckets are never evicted from `_hits`, enabling unbounded memory growth under churned IPs/keys. | **To fix** (periodic pruning + hard key cap) |
| SEC-003 | **High** | Dependency (`frontend/package-lock.json`) | **`npm audit --omit=dev` reports 2 vulnerabilities (1 high, 1 moderate):** `next@15.x` bundles vulnerable `postcss <=8.5.22` (GHSA-qx2v-qp2m-jg93, GHSA-6g55-p6wh-862q, GHSA-fxqj-rqcc-2cmp, GHSA-r28c-9q8g-f849). Fix requires breaking upgrade to `next@16.5.3`. | **Documented** (do NOT perform breaking major upgrade blindly without approval) |
| SEC-004 | **Medium** | Attack Surface (`backend/app/main.py:21-24,47-55`) | **Swagger UI / OpenAPI exposed unconditionally in production:** `/api/v1/docs`, `/api/v1/openapi.json`, `/docs`, and `/openapi.json` remain publicly reachable when `APP_ENV=production`. | **To fix** (disable docs/OpenAPI routes in `production`) |
| SEC-005 | **Medium** | Auth / CSRF (`backend/app/api/v1/routes/auth.py:72-80`) | **Missing `Origin` check on `POST /auth/google`:** Pre-auth login does not verify `Origin` against the CORS allowlist when present (login-CSRF defense-in-depth). | **To fix** (add `require_origin_if_present`) |
| SEC-006 | **Medium** | Information Disclosure (`backend/app/services/org_service.py:213-227`) | **Email enumeration in `add_member`:** Returns distinct errors for unknown email (`404 TARGET_USER_NOT_FOUND`) vs existing member (`409 MEMBER_ALREADY_EXISTS`) vs added (`201`). Restricted to org `owner` only, reducing exposure. | **Documented** (low real-world risk, requires authenticated org owner) |
| SEC-007 | **Low** | CSP / Hardening (`frontend/next.config.ts`) | `script-src` includes `'unsafe-inline'` (standard Next.js App Router default without per-request nonces). `'unsafe-eval'` is properly disabled in production, `object-src 'none'`, `frame-ancestors 'none'`, `nosniff`, `DENY`, `Referrer-Policy`, and `Permissions-Policy` are all enabled. | **Documented** |
| SEC-008 | **Low** | Ops / Infra (`backend/app/services/storage_service.py`, `donation_service.py`) | Upload `verify-upload` checks magic bytes, MIME, size, and active markup in Python, but live bucket fetch & ClamAV antivirus scanning remain unconfigured (no storage infra). | **Documented** |
| SEC-009 | **Info** | Secrets scan | Full scan across trackable files found **zero real secrets**. Only hits were local test/CI dummy URLs (`postgres:postgres@127.0.0.1` in `ci.yml`/`alembic.ini` and unit-test fixtures). `.env` files are properly ignored by `.gitignore`. | **Passed** |
| SEC-010 | **High** | CSP / Maps (`frontend/next.config.ts:25`) | `img-src https://*.tile.openstreetmap.org` blocked bare `https://tile.openstreetmap.org` map tiles (152 blocked requests in `/demo?role=ngo`). | **Fixed & verified** (0 CSP errors in Playwright) |
| SEC-011 | **High** | Auth Race (`backend/app/repositories/auth_repo.py:91`) | Concurrent `POST /auth/refresh` requests could read an unlocked `RefreshSession` row before revocation committed. | **Fixed** (`FOR UPDATE`) |
| SEC-012 | **Medium** | Upload Security (`backend/app/policies/upload_security.py:88`) | Active markup scan (`<svg`, `<script`, `<?php`) only inspected the first `4,096` bytes of uploaded images. | **Fixed & tested** (scans full bounded payload) |
| SEC-013 | **Medium** | Transport (`backend/app/services/storage_service.py:69`) | Presigned S3/R2 upload helper did not reject `http://` endpoints in `staging`/`production`. | **Fixed & tested** (enforces `https://`) |
| SEC-014 | **Low** | Concurrency Lock Order (`allocation_service.py` vs `delivery_service.py`) | `release_allocation` locks `listing → allocation → delivery`, whereas `verify_handover` locks `delivery → allocation`. Simultaneous release + verify-pickup can trigger a clean PostgreSQL deadlock abort (safe, no corruption; align lock order post-pilot). | **Documented** |

## 2. Authorization & Role Matrix Audit

Verified across all 17 route modules:
- **Unauthenticated access to protected routes:** Rejected with `401 UNAUTHENTICATED` via `get_current_user` (`rb_access` HttpOnly cookie).
- **Mass assignment / privilege escalation:** Every request Pydantic schema uses `model_config = ConfigDict(extra="forbid")`. Users cannot pass `is_platform_admin`, `verification_status`, or `membership_role` on self-update (`PATCH /me` only accepts `display_name` and `preferred_language`).
- **Admin routes (`/api/v1/admin/*`):** Every route requires `require_admin` (`user.is_platform_admin` read from DB).
- **Cross-org IDOR:** `get_organization`, `update_organization`, `add_member`, `submit_verification`, `update_listing`, `publish_listing`, `accept_request`, `confirm_allocation`, `release_allocation`, `get_delivery`, `verify_handover`, and `report_incident` all verify active DB membership or assignment.
- **Unverified NGOs:** Blocked from creating requests (`ORG_NOT_APPROVED`), browsing donations, and listing volunteers.
- **Exact pickup/drop-off addresses:** Withheld in public browse (`reveal_exact_address=False`), withheld in `/api/v1/demo/snapshot` (rounded ~1 km), and withheld from volunteers on cancelled/failed deliveries.
- **Refresh token reuse detection:** Revokes entire `family_id` on replay (`auth_service.py:173-181`).
- **OTP/QR handovers:** HMAC-SHA256 hashed OTP + SHA-256 hashed QR token, single-use (`used_at`), TTL enforced, 5-attempt lockout, constant-time `hmac.compare_digest`.
- **Internal cron routes (`/api/v1/internal/jobs/*`):** Hidden from OpenAPI, guarded by `hmac.compare_digest` on `X-Cron-Secret`, returns `503` if secret is placeholder in staging/prod.
- **Public `/api/v1/demo/snapshot`:** Strictly filters `DEMO %` / `RB-DEMO-%` / `demo-%@demo.local` and returns `404 DEMO_DISABLED` in staging/production.
- **SQL injection:** All queries use SQLAlchemy parameterized bindings; no raw string-interpolated SQL found.
