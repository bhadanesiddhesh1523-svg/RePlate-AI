# ARCHITECTURE.md — RescueBite AI

Last updated: 2026-12-21 · Status: specification (pre-build). Volatile details (versions, pooler behavior, model IDs, host limits) must be verified against current official docs in the phase that uses them.

## 1. System overview
```
Browser ──HTTPS──▶ Next.js (Vercel)
                    │  /api/* rewrite → same-origin cookies
                    ▼
               FastAPI (modular monolith)
   routes → services → repositories → Neon PostgreSQL
                │
                ├─ policies/  pure functions: transitions, eligibility,
                │             scoring, urgency (no I/O, unit-tested)
                ├─ ai/        Groq, advisory only
                ├─ storage/   signed uploads (Cloudinary or S3-compatible)
                ├─ notify/    email now; web push later
                └─ geo/       cached geocoding
External cron ──▶ POST /internal/jobs/{name}  (secret header) → idempotent jobs
```

## 2. Principles
1. Modular monolith for a single developer (ADR-0001).
2. Next.js is presentation only; business logic lives in FastAPI.
3. PostgreSQL is the source of truth; invariants live in constraints **and** transactions (ADR-0003).
4. Deterministic rules decide; AI only drafts and explains (ADR-0006).
5. The core flow works with every optional provider (Groq, push, maps) switched off.
6. Everything critical is audited and idempotent.

## 3. Backend modules
`core` (settings, logging, security, errors, deps) · `auth` · `users` · `organizations` · `donations` · `food_safety` · `requests` · `allocations` · `matching` · `deliveries` · `notifications` · `ai` · `analytics` · `admin` · `jobs` · `policies` (shared pure rules).

Layering: **routes** (HTTP, schemas, auth deps) → **services** (use-cases, transactions) → **repositories** (SQL). Policies are called by services and are never allowed to import repositories.

## 4. Authentication and sessions (ADR-0002)
1. Google Identity Services returns a credential in the browser.
2. Browser POSTs it to `/api/v1/auth/google` (through the Next.js rewrite).
3. Backend verifies signature, issuer, audience, expiry, and `email_verified` with Google's official library. Client-decoded claims are never trusted.
4. Match or create the user by the stable Google `sub` (`auth_accounts`).
5. Issue a 15-minute access token and a rotating refresh token (14 days; hash stored; family id for reuse detection).
6. Cookies: `HttpOnly; Secure; SameSite=Lax`. CSRF: double-submit token header on state-changing requests. No tokens in `localStorage`.
7. Refresh reuse (an already-rotated token) revokes the whole family.
8. Roles are loaded from the DB on each request: org membership + org type + platform-admin flag. Never from the client.
9. Strict CORS allowlist; no wildcard with credentials.

## 5. Authorization model
- **Donor staff:** member of an *approved donor* org.
- **NGO staff:** member of an *approved NGO* org.
- **Volunteer:** user with an *approved* volunteer profile (org membership not required).
- **Admin:** `users.is_platform_admin`.
- Org-scoped resources are checked by membership on every call. Unapproved/suspended orgs lose restricted workflows immediately.

## 6. Allocation (the critical path)
Requests are **non-binding interest** and do not reserve quantity. **Accept performs the atomic allocation** (ADR-0003).
```
BEGIN
  look up Idempotency-Key → replay stored response if seen
  SELECT listing FOR UPDATE
  assert listing.lifecycle_status = PUBLISHED and now < pickup_end_at
  assert donor org and NGO org are approved and active
  assert request.status = PENDING and request.listing_id = listing.id
  grant = min(request.requested_quantity, listing.quantity_available)   -- or reject if grant < minimum
  assert grant > 0
  INSERT allocation (RESERVED, reservation_expires_at)
  UPDATE listing SET quantity_available = quantity_available - grant
  UPDATE request SET status = ACCEPTED
  INSERT audit_log, listing_status_history (if applicable)
COMMIT
```
Invariant (checked in tests and a nightly job): `quantity_total = quantity_available + Σ quantity of active allocations (reserved, confirmed, collected, distributed)`. Releasing or expiring an allocation restores the quantity in the same transaction. Fulfilment (unallocated / partial / full) is **derived**, not stored (ADR-0004).

## 7. Matching
**Hard filters** (all must pass): listing PUBLISHED and `now < pickup_end_at`; NGO approved/active; diet compatible; quantity available; mandatory declarations present; **feasibility**: `now + prep_buffer + est_travel ≤ pickup_end_at` and `pickup_end_at + transit_buffer ≤ declared_last_consumption_at`.

**Score** (configurable, stored in `app_config`, version stamped on every recommendation): urgency 30%, distance 25%, quantity fit 20%, diet/category compatibility 15%, NGO capacity fit 10%. Initial normalizations, all experimental: urgency = 1 − time_remaining/window; distance = max(0, 1 − d/service_radius); quantity fit = min(ngo_remaining_capacity, available)/available; compatibility = share of listing attributes the NGO accepts; capacity = 1 − utilization. Weights are experimental, not validated constants. The API returns the per-factor breakdown. A human accepts; the model never allocates.

## 8. Location
Store exact coordinates only where consented. Public discovery uses coordinates rounded to ~1 km (`public_lat/public_lon`). Exact pickup address and coordinates go only to users with an accepted request or assignment. MVP distance = tested Haversine on lat/lon; confirm PostGIS support in the Neon project before relying on it. Cache geocoding; always allow manual address entry.

## 9. Handover verification
Pickup token is shown to the donor org; drop-off token to the NGO; the volunteer submits it. OTP = 6 digits stored as HMAC(server secret, per-delivery salt), 15-minute expiry, 5-attempt cap, single use. QR carries a random 128-bit token stored as a SHA-256 hash. Raw secrets are never logged or returned after issue.

## 10. Jobs (ADR-0005)
External cron (GitHub Actions schedule or host cron) calls `POST /internal/jobs/{name}` with a secret header. Each job takes `pg_try_advisory_xact_lock` inside a transaction (transaction-level locks, because pooled connections make session locks unsafe) and records a `job_runs` row. Jobs are idempotent.
| Job | Cadence | Does |
|---|---|---|
| `expire_listings` | 5 min | Closes requestability at pickup end; sets EXPIRED/CLOSED per rules |
| `expire_reservations` | 5 min | Expires un-confirmed reservations, restores quantity, notifies, escalates |
| `escalate_stalled` | 10 min | Re-notifies or suggests alternate NGOs for stalled requests/pickups |
| `send_reminders` | 5 min | Pickup reminders (dedupe-keyed) |
| `purge_expired_tokens` | daily | Removes expired handover tokens and refresh sessions |
| `check_invariants` | daily | Verifies the quantity invariant and reports violations |

## 11. Notifications
In-app (polled via TanStack Query at first) + email. Each notification has a `dedupe_key` (unique per user) so escalation cannot spam. Preferences per user. Web push only if justified later.

## 12. File uploads
Signed direct uploads to object storage. Allowlisted MIME types, size limits, random object keys, content inspection, never executed or served inline from the app origin. Verification documents are private; images are public-by-URL only if the provider's access controls are reviewed. No binary data in Postgres.

## 13. AI module
Backend-only. See `AI_GUARDRAILS.md`. Model IDs come from env vars; vision is optional and used only when a currently supported model is confirmed.

## 14. Frontend
Next.js App Router + TypeScript. Server components for public pages; client components for dashboards. TanStack Query for API state. React Hook Form + Zod for UX validation (the server validates again). `next-intl` for en/hi/mr. API types generated from FastAPI's OpenAPI with `openapi-typescript` in CI so contracts cannot drift. Features organized under `features/<domain>/`. Deadline display uses server time offset (see `DESIGN.md`).

## 15. Observability and ops
Structured JSON logs with request IDs; no secrets, tokens, full addresses, or documents in logs. `/health` (liveness) and `/ready` (DB check). Optional error monitoring (e.g., Sentry) behind an env flag. Dependency scanning in CI.

## 16. Rate limits (initial)
Auth 10/min/IP · AI 20/min/user · uploads 10/min/user · OTP attempts 5 per token · general API 120/min/user. A single-instance in-memory limiter is acceptable for the MVP; document the multi-instance caveat.

## 17. Environments and CI
Local (Neon dev branch or local Postgres) → staging (optional) → production. CI (GitHub Actions): lint, type-check, pytest against a Postgres service or Neon branch, Playwright E2E, axe checks, contrast script, OpenAPI type-generation check. Migrations run with the direct connection string.

## 18. Environment variables (names only)
Backend:
```env
APP_ENV=development
APP_SECRET_KEY=replace_me
JWT_SIGNING_KEY=replace_me
JWT_ALGORITHM=HS256
ACCESS_TOKEN_MINUTES=15
REFRESH_TOKEN_DAYS=14
OTP_HMAC_KEY=replace_me
CRON_SECRET=replace_me
FRONTEND_ORIGIN=http://localhost:3000
BACKEND_ORIGIN=http://localhost:8000
DATABASE_URL=postgresql+asyncpg://...      # pooled runtime (verify driver/pooler compatibility)
DATABASE_URL_DIRECT=postgresql://...       # migrations
GOOGLE_CLIENT_ID=replace_me
GOOGLE_CLIENT_SECRET=replace_me_if_using_code_exchange
GROQ_API_KEY=replace_me
GROQ_TEXT_MODEL=verify_current_model_id
GROQ_VISION_MODEL=verify_current_vision_model_id
OBJECT_STORAGE_PROVIDER=cloudinary_or_s3
OBJECT_STORAGE_CREDENTIALS=replace_me
EMAIL_PROVIDER_API_KEY=replace_me_if_used
SENTRY_DSN=optional
```
Frontend: `NEXT_PUBLIC_GOOGLE_CLIENT_ID`, `NEXT_PUBLIC_APP_URL`, `BACKEND_INTERNAL_URL` (used by rewrites). Never commit `.env`.

## 19. Repository layout (preserve working equivalents)
```
rescuebite-ai/
├── AGENTS.md  CLAUDE.md  README.md
├── frontend/  app/(public)|(auth)|(dashboard)  components/  features/  hooks/  lib/  messages/{en,hi,mr}.json  types/
├── backend/   app/{main.py,core,db,models,schemas,repositories,services,policies,jobs,api/v1/routes,tests}  alembic/  pyproject.toml  .env.example
└── docs/
```

## 20. Open decisions (resolve in the noted phase)
Object storage provider (Phase 6) · backend host and cold-start behavior (Phase 11) · email provider (Phase 5/9) · geocoding provider and map tile source policy (Phase 7) · PostGIS availability (Phase 7) · Groq model IDs (Phase 8) · reservation TTL and buffers (Phase 6) · cron mechanism (Phase 9/11).
