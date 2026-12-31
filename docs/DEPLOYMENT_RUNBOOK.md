# DEPLOYMENT_RUNBOOK.md — RePlate AI

> Phase 11 Deployment Runbook & Rollback Plan.  
> Production readiness MUST NOT be claimed until all smoke tests pass against the deployed environment, Phase 10 security/UAT gates pass, and every item in `docs/SAFETY_AND_COMPLIANCE.md` §6 (Pilot Gate) is satisfied.

---

## 1. Production Topology

| Layer | Role | Notes |
|---|---|---|
| **Frontend** | Next.js App Router (Vercel) | Serves UI over HTTPS; proxies `/api/*` to FastAPI via `BACKEND_INTERNAL_URL` so auth cookies remain same-origin (`ADR-0002`). |
| **Backend** | FastAPI modular monolith | Runs `uvicorn app.main:app --host 0.0.0.0 --port $PORT --workers 1` behind platform TLS termination (single worker preserves in-memory rate-limit counters; see §8). |
| **Database** | Neon PostgreSQL | Pooled `-pooler` endpoint for `DATABASE_URL` (runtime); direct unpooled endpoint for `DATABASE_URL_DIRECT` (`alembic upgrade head`). |
| **Scheduled Jobs** | GitHub Actions (`.github/workflows/cron.yml`) | Triggers `POST /api/v1/internal/jobs/{name}` every 5 minutes (`X-Cron-Secret`, `ADR-0005`). |
| **Optional Providers** | Groq, S3-compatible / Cloudinary storage, Email, OSM/Nominatim | Core flows run even when Groq or email is unconfigured (`AGENTS.md` Rule 4). |

---

## 2. Environment Variables (Names Only)

Never commit `.env` or secret values. Set these in the hosting provider's secret manager.

### Backend (`FastAPI`)
- `APP_ENV` (`production`)
- `APP_SECRET_KEY` (unique random ≥32 chars; `replace_me*` rejected in staging/production)
- `JWT_SIGNING_KEY` (unique random ≥32 chars; `replace_me*` rejected; alias `JWT_SECRET_KEY` is also accepted if `JWT_SIGNING_KEY` is unset)
- `JWT_ALGORITHM` (`HS256`)
- `ACCESS_TOKEN_MINUTES` (`15`)
- `REFRESH_TOKEN_DAYS` (`14`)
- `OTP_HMAC_KEY` (unique random ≥32 chars; `replace_me*` rejected)
- `CRON_SECRET` (unique random ≥32 chars; `replace_me*` rejected)
- `FRONTEND_ORIGIN` (exact HTTPS origin(s), comma-separated, e.g. `https://app.rescuebite.example`; no `*`, no `http://`, no `localhost`)
- `BACKEND_ORIGIN` (exact HTTPS backend origin, e.g. `https://api.rescuebite.example`)
- `DATABASE_URL` (Neon pooled PostgreSQL connection string)
- `DATABASE_URL_DIRECT` (Neon direct unpooled PostgreSQL connection string for Alembic migrations)
- `GOOGLE_CLIENT_ID` (must match `NEXT_PUBLIC_GOOGLE_CLIENT_ID`)
- `GOOGLE_CLIENT_SECRET` (only if code exchange is used later)
- `GROQ_API_KEY` (optional; backend-only)
- `GROQ_TEXT_MODEL` (e.g. `openai/gpt-oss-20b`, verified against Groq docs)
- `GROQ_VISION_MODEL` (optional vision model ID)
- `GROQ_TIMEOUT_SECONDS` (`15.0`)
- `GROQ_MAX_RETRIES` (`2`)
- `AI_RATE_LIMIT_PER_MIN` (`20`)
- `AUTH_RATE_LIMIT_PER_MIN` (`10`)
- `UPLOAD_RATE_LIMIT_PER_MIN` (`10`)
- `API_RATE_LIMIT_PER_MIN` (`120`)
- `ALLOW_DEMO_SEED` (`false` — rejected if `true` in staging/production)
- `OBJECT_STORAGE_PROVIDER`
- `OBJECT_STORAGE_CREDENTIALS`
- `OBJECT_STORAGE_ENDPOINT`
- `OBJECT_STORAGE_BUCKET`
- `OBJECT_STORAGE_REGION`
- `TRANSIT_BUFFER_MINUTES` (`30`)
- `RESERVATION_TTL_MINUTES` (`30`)
- `PREP_BUFFER_MINUTES` (`15`)
- `GEOCODING_PROVIDER`
- `GEOCODING_USER_AGENT`
- `EMAIL_PROVIDER_API_KEY`
- `SENTRY_DSN` (optional)

### Frontend (`Next.js` on Vercel)
- `NEXT_PUBLIC_APP_URL` (exact HTTPS frontend origin)
- `NEXT_PUBLIC_GOOGLE_CLIENT_ID` (same Web client ID as `GOOGLE_CLIENT_ID`)
- `BACKEND_INTERNAL_URL` (server-side HTTPS origin of FastAPI used by `next.config.ts` `/api/:path*` rewrite)
- `NEXT_PUBLIC_MAP_TILE_URL` (tile template URL per `ADR-0011`)

### GitHub Actions Secrets (`.github/workflows/cron.yml`)
- `API_BASE_URL` (exact HTTPS backend origin, e.g. `https://api.rescuebite.example`)
- `CRON_SECRET` (must match backend `CRON_SECRET`)

---

## 3. HTTPS, Cookies, CORS, and Security Headers

1. **TLS Termination**: Serve both frontend and backend strictly over HTTPS (`https://`). Reject plain HTTP at the edge/load balancer.
2. **Cookies (`backend/app/api/v1/routes/auth.py`)**: When `APP_ENV != "development"`, `rb_access`, `rb_refresh`, and `rb_csrf` are issued with `Secure=True`, `SameSite=Lax`, and `HttpOnly=True` on access/refresh tokens.
3. **Exact CORS Origins (`backend/app/core/config.py` + `main.py`)**: `FRONTEND_ORIGIN` is parsed into an explicit origin allowlist with `allow_credentials=True`. `Settings` rejects `*`, `http://`, and `localhost`/`127.0.0.1` in `APP_ENV=production`.
4. **Security Headers**: Both FastAPI (`middleware.py`) and Next.js (`next.config.ts`) emit `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: strict-origin-when-cross-origin`, and `Strict-Transport-Security: max-age=31536000; includeSubDomains` in production.

---

## 4. Google OAuth Production Setup

1. In Google Cloud Console → **APIs & Services → Credentials → OAuth 2.0 Client ID (Web application)**:
   - **Authorized JavaScript origins**: add ONLY the exact production origin `https://<your-frontend-domain>` (do NOT keep `http://localhost:3000` in the production OAuth client).
   - **Authorized redirect URIs**: Google Identity Services (`gsi/client`) returns an ID token credential directly to the browser callback and POSTs it to `/api/v1/auth/google`; no browser redirect URI is required unless OAuth authorization-code flow is added later.
2. Ensure OAuth Consent Screen is configured with production privacy policy URL, terms URL, and verified app domain before opening to external users.
3. Verify `GOOGLE_CLIENT_ID` (backend) and `NEXT_PUBLIC_GOOGLE_CLIENT_ID` (frontend) match the production Web client ID.

---

## 5. Next.js Rewrite to Backend

`frontend/next.config.ts` rewrites `/api/:path*` → `${BACKEND_INTERNAL_URL}/api/:path*` (stripping any trailing slash).
- In Vercel production environment settings, set `BACKEND_INTERNAL_URL` to `https://<your-backend-domain>` (never `http://127.0.0.1:8000`).
- Verify `curl -i https://<your-frontend-domain>/api/v1/health` returns `200 OK` JSON from FastAPI with `X-Request-ID`.

---

## 6. External Cron Schedule & Health Checks

### Scheduled Jobs (`.github/workflows/cron.yml`)
- Runs every 5 minutes (`*/5 * * * *`):
  - `expire_reservations`
  - `expire_listings`
  - `send_reminders`
  - `escalate_stalled`
- Runs daily in the `00:00–00:04 UTC` window (and on manual `workflow_dispatch`):
  - `purge_expired_tokens`
  - `check_invariants`
- Note: GitHub Actions scheduled cron can experience 3–15 minute queue delays during peak UTC hours. All job endpoints take `pg_try_advisory_xact_lock` inside a transaction and log `job_runs` rows (`ADR-0005`), so retries and overlapping triggers are safe and idempotent.

### Health Checks
- **Liveness**: `GET /health` and `GET /api/v1/health` (no DB dependency; returns `200 {"status": "ok"}`).
- **Readiness**: `GET /ready` and `GET /api/v1/ready` (runs `SELECT 1` against Neon; returns `503 {"status": "degraded"}` in `staging`/`production` if DB is unconfigured or unreachable).

---

## 7. Database Migrations, Backups, and Restore Notes

### Migration Procedure
1. Create a pre-migration Neon snapshot/branch from the production branch (`main`) in Neon Console or `neonctl branches create`.
2. Verify current revision:
   ```bash
   cd backend
   alembic current
   ```
3. Run migrations using the **direct** (unpooled) connection string (`DATABASE_URL_DIRECT`):
   ```bash
   DATABASE_URL_DIRECT="postgresql://..." alembic upgrade head
   ```
4. Verify `/api/v1/ready` returns `200 {"status": "ok", "checks": {"database": "ok"}}` and run `check_invariants`.

### Backups & Restore Notes (Neon PostgreSQL)
- **Neon Point-in-Time Restore (PITR)**: Confirm your Neon plan's restore window (e.g., 24h on Free vs 7–30 days on paid plans) and verify PITR branching works before accepting real users.
- **Logical Backups**: Schedule periodic `pg_dump --format=custom --no-owner` against `DATABASE_URL_DIRECT` to encrypted off-provider storage for compliance retention:
  ```bash
  pg_dump --format=custom --no-owner --dbname="$DATABASE_URL_DIRECT" -f rescuebite_$(date -u +%Y%m%dT%H%M%SZ).dump
  ```
- **Restore Drill**: Restore into a fresh Neon branch first (`pg_restore --clean --if-exists --no-owner` or Neon branch PITR), run `alembic current`, run `check_invariants`, and validate before promoting or cutting over `DATABASE_URL`.

---

## 8. Logging, Rate Limits, and Provider Usage Limits

### Logging
- Structured JSON logs (`backend/app/core/logging.py`) include `timestamp`, `level`, `logger`, `message`, and `request_id`.
- Never log secrets, raw OTP/QR/JWT/refresh tokens, full street addresses, or verification documents (`SAFETY_AND_COMPLIANCE.md` §5).

### Application Rate Limits (`backend/app/core/rate_limit.py` & `app/ai/rate_limit.py`)
| Scope | Default Limit | Key | Enforced On |
|---|---|---|---|
| Auth | `10 / min` | Client IP (`X-Forwarded-For` first hop) | `POST /api/v1/auth/google`, `POST /api/v1/auth/refresh` |
| AI | `20 / min` | Authenticated user ID | `POST /api/v1/ai/*` |
| Uploads | `10 / min` | Authenticated user ID | `POST /api/v1/donations/{id}/images`, `POST /api/v1/organizations/{id}/verification-documents` |
| Handover OTP | `5 attempts / token` | Delivery handover token | Delivery OTP confirm endpoints |
| General API | `120 / min` | Authenticated user ID (fallback IP) | All `/api/v1/*` except health, ready, internal jobs |

> **Multi-instance caveat**: Rate-limit buckets are stored in process memory (`ARCHITECTURE.md` §16). Run 1 worker/instance on MVP, or migrate buckets to Redis/Postgres before horizontal scaling.

### Provider Usage Limits (Verify Current Quotas Before Launch)
- **Neon PostgreSQL**: Connection limits on `-pooler` vs direct; compute auto-suspend (cold start latency on first request after idle); storage & PITR history window per plan.
- **Vercel (Frontend)**: Bandwidth, serverless function execution timeout/concurrency for `/api/*` rewrites, preview vs production env separation.
- **Backend Host (Pending Selection)**: Cold-start delay on free/sleep tiers (keep health probe interval mindful of sleep vs awake cost), memory ceiling, request timeout ≥20s for Groq calls.
- **Groq API**: Free/Developer tier RPM, RPD, and TPM caps; `GROQ_TIMEOUT_SECONDS=15.0`, `GROQ_MAX_RETRIES=2`, and `AI_RATE_LIMIT_PER_MIN=20` bound usage. Core flows work if Groq is disabled or 429s.
- **OpenStreetMap / Nominatim (`ADR-0011`)**: Nominatim usage policy limits public API to ≤1 req/sec with an identifying `GEOCODING_USER_AGENT` and requires result caching; public OSM tile servers prohibit heavy bulk scraping.
- **Object Storage (S3/R2/Cloudinary)** & **Email Provider**: Configure bucket CORS to allow direct browser PUTs only from `FRONTEND_ORIGIN`, enforce file size/MIME limits, and monitor monthly egress/email send quotas.

---

## 9. Demo Data Removal & Seed Guard

- `backend/scripts/seed_demo.py` refuses to execute (`exit 1`) whenever `APP_ENV` is `staging` or `production`, or when `ALLOW_DEMO_SEED` is not explicitly `true` in `development`.
- `Settings` rejects `ALLOW_DEMO_SEED=true` in `staging` and `production`.
- Before opening production, verify zero `@demo.local` users or `DEMO %` organizations exist:
  ```bash
  cd backend
  python scripts/smoke_test.py --backend-url "$BACKEND_ORIGIN" --frontend-url "$FRONTEND_ORIGIN" --require-https --check-no-demo
  ```

---

## 10. Deployment Runbook

1. Confirm CI is green on the release commit (`ruff`, `mypy`, `pytest` against PostgreSQL, frontend `lint`, `typecheck`, `build`, Playwright + axe).
2. Confirm `APP_ENV=production`, `ALLOW_DEMO_SEED=false`, non-placeholder secrets, exact `https://` `FRONTEND_ORIGIN` and `BACKEND_ORIGIN`, and matching `GOOGLE_CLIENT_ID` / `NEXT_PUBLIC_GOOGLE_CLIENT_ID`.
3. Create a pre-deploy Neon branch backup (`main-pre-<date>`).
4. Run `alembic upgrade head` using `DATABASE_URL_DIRECT`.
5. Deploy backend service and verify `GET https://<backend>/api/v1/ready` returns `200` with `database: "ok"`.
6. Deploy frontend on Vercel with `BACKEND_INTERNAL_URL=https://<backend>` and verify `GET https://<frontend>/api/v1/health` returns `200`.
7. Run smoke tests:
   ```bash
   cd backend
   python scripts/smoke_test.py \
     --backend-url https://<backend> \
     --frontend-url https://<frontend> \
     --require-https \
     --check-no-demo
   ```
8. Trigger `.github/workflows/cron.yml` manually (`workflow_dispatch`, `job_name=check_invariants`) and confirm `200 OK`.
9. Verify Google Sign-In manually on `https://<frontend>/login`.

---

## 11. Rollback Plan

1. **Frontend Regression**: In Vercel, promote the previous working production deployment (instant rollback; takes effect immediately without rebuild).
2. **Backend Regression (No Incompatible Schema Change)**: Redeploy the previous backend container/commit in your backend host; verify `/api/v1/ready` returns `200`.
3. **Database Migration Issue**:
   - Prefer an additive **forward-fix migration** if data was written after deploy.
   - If the deploy failed immediately and no new production traffic landed, restore from the pre-deploy Neon branch (`main-pre-<date>`) or use Neon PITR to the timestamp immediately before `alembic upgrade head`, then roll back the backend deployment.
4. **Provider Outage (Groq / Email / Geocoding)**:
   - Unset `GROQ_API_KEY` (or leave degraded): core donation, allocation, and handover workflows continue without AI.
   - Unset `EMAIL_PROVIDER_API_KEY`: in-app notifications continue; email state shows unconfigured.
5. **Security Incident / Secret Leak**:
   - Rotate `APP_SECRET_KEY`, `JWT_SIGNING_KEY`, `OTP_HMAC_KEY`, `CRON_SECRET`, and compromised provider keys immediately; rotating `JWT_SIGNING_KEY` invalidates active access tokens, and revoking `refresh_sessions` forces clean re-authentication.

---

## 12. Pilot Readiness Gate (`docs/SAFETY_AND_COMPLIANCE.md` §6)

Real-world operation MUST NOT begin until every item is completed and signed off:
- [ ] Partner organizations have agreed to participate (named, in writing).
- [ ] Legal/FSSAI and food-safety review of workflows and declarations completed.
- [ ] Partner SOPs for storage, transport, and handover agreed.
- [ ] Terms of use, privacy notice, and retention policy published.
- [ ] Incident response contact and process staffed.
- [ ] Organizations and volunteers verified by an admin.
- [ ] Demo data removed from the production database.
- [ ] Production smoke tests pass against live URLs.
