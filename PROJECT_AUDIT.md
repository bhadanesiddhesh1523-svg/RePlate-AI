# RescueBite AI — Project Audit (Phase 0)

> Date: 2026-12-30  
> Auditor: Staff Software Engineer / Security Auditor / QA Architect  
> Repository: `RePlate-AI` (`https://github.com/bhadanesiddhesh1523-svg/RePlate-AI.git`)  
> Branch baseline: `main` (no commits existed at audit start — all files were untracked)

## 1. Architecture Summary

| Layer | Technology | Entry Point |
|---|---|---|
| Frontend | Next.js 15 (`^15.2.0`) App Router, React 19, TypeScript 5.7, Tailwind CSS 4, `next-intl` 4 (`en`/`hi`/`mr`), Leaflet 1.9, Lucide icons | [frontend/app/layout.tsx](frontend/app/layout.tsx) |
| Backend | FastAPI modular monolith (`routes → services → repositories → policies`), Python 3.12+, Pydantic v2, SQLAlchemy 2.x async (`psycopg3`), Alembic | [backend/app/main.py](backend/app/main.py) |
| Database | PostgreSQL (Neon serverless configured locally; `postgis=False`, Haversine distance query used) | [backend/alembic/versions/0001_initial_schema.py](backend/alembic/versions/0001_initial_schema.py) |
| Auth | Google Identity Services ID token verification + HttpOnly JWT access cookie (`rb_access`) + rotating DB-backed refresh cookie (`rb_refresh`) + double-submit CSRF cookie/header (`rb_csrf` / `X-CSRF-Token`) | [backend/app/api/v1/routes/auth.py](backend/app/api/v1/routes/auth.py) |
| AI | Optional Groq backend integration (text + vision) with strict JSON schema validation, PII stripping, refusal guardrails, and offline fallbacks | [backend/app/ai/service.py](backend/app/ai/service.py) |
| Testing | Backend `pytest` + `ruff` + `mypy --strict`; Frontend `eslint` + `tsc --noEmit` + contrast script + Playwright + `@axe-core/playwright` | `.github/workflows/ci.yml` |
| Scheduled Jobs | GitHub Actions cron calling `/api/v1/internal/jobs/{job}` with `X-Cron-Secret` and PostgreSQL advisory locks | `.github/workflows/cron.yml` |

## 2. Routes, Modules, and Roles

### Roles (enforced server-side from DB state)
1. **Donor** (`organizations.type = 'donor'`, `organization_members` role `owner|manager|staff`)
2. **NGO** (`organizations.type = 'ngo'`, requires `verification_status = 'approved'` before requesting food)
3. **Volunteer** (`volunteer_profiles`, requires `verification_status = 'approved'` before accepting/progressing tasks)
4. **Platform Admin** (`users.is_platform_admin = true`, operates on the `night` Dispatch Desk surface)

### Frontend Routes
- `/` — Editorial landing page with asymmetric hero, 3 DEMO tickets, 5-stop timeline, refusal rules, and 3 role sections
- `/demo` — Interactive 4-role synthetic showcase backed by read-only `GET /api/v1/demo/snapshot` (blocked with `404` in staging/prod)
- `/login` — Google Sign-In screen (placeholder client ID in local `.env`)
- `/dashboard?role=donor|ngo|volunteer|admin` — Role-aware shell protected by `DashboardAuthGate` (`/api/v1/me`)
- `/styleguide` — Dev-only design system page (`404` in production)

### Backend API Routers (`/api/v1`)
17 active routers: `health`, `demo`, `auth`, `organizations`, `volunteers`, `donations`, `requests`, `allocations`, `matching`, `deliveries`, `geo`, `ai`, `notifications`, `incidents`, `analytics`, `internal_jobs` (excluded from OpenAPI), `admin`.

## 3. Incomplete Features, Placeholders, Dead/Duplicate Code

| Item | Status | Notes |
|---|---|---|
| `backend/app/api/v1/routes/demo-workspace.tsx` | **Stray duplicate** | Byte-for-byte identical copy of `frontend/features/demo/demo-workspace.tsx` (SHA-256 matched). Remove on feature branch. |
| Google OAuth credentials | **Placeholder** | `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `NEXT_PUBLIC_GOOGLE_CLIENT_ID` are `replace_me` in local `.env`. Real login requires user's OAuth client. |
| App secrets in local `.env` | **Placeholder** | `APP_SECRET_KEY`, `JWT_SIGNING_KEY`, `OTP_HMAC_KEY`, `CRON_SECRET` are `replace_me*` (correctly rejected by `Settings.validate_production_secrets` in staging/prod). |
| Object storage / R2 / S3 | **Not configured** | `OBJECT_STORAGE_*` empty; upload verification performs Python magic-byte/markup checks only (no ClamAV or bucket fetch). |
| Email provider | **Not configured** | `EMAIL_PROVIDER_API_KEY` empty; notifications operate in `in_app_only` mode. |
| Error monitoring (Sentry) | **Not configured** | `SENTRY_DSN` empty. |
| Redis / shared rate limiter | **Not configured** | Single-instance in-memory sliding-window limiter used (documented caveat in `rate_limit.py`). |
| Legal / FSSAI / DPDP review | **Pending human sign-off** | Checklist exists at `docs/LEGAL_FSSAI_REVIEW_CHECKLIST.md`. |
| Git history | **No commits** | Initial baseline commit needed; `frontend/test-results/` and `frontend/playwright-report/` were missing from `.gitignore`. |
| `rescuebite-ai-spec*.zip` | **Backup archives** | Two 139 KB zip files in root; `ZipFile::OpenRead` reported an invalid central directory offset. Left untouched (not deleted without authorization). |

## 4. Strengths Already Present

- Clean `routes → services → repositories → policies` separation with pure policy modules.
- Strong DB invariants: `CHECK` constraints, partial unique indexes (`one pending request per listing+NGO`), `UNIQUE(request_id)` on allocations, `Numeric(10, 2)` columns, `timestamptz` UTC storage, and `row_version`.
- Row-level locking (`SELECT ... FOR UPDATE`) in allocation and delivery flows, plus `Idempotency-Key` persistence and payload hashing.
- Server-derived RBAC, HttpOnly cookies, refresh token family reuse detection, double-submit CSRF, and strict `extra="forbid"` Pydantic request schemas.
- Distinctive, cohesive "Dispatch Desk" design system (`#f4efe4` paper, `#17140f` ink, `#f2b01e` turmeric, `#c8381e` chili, `#2e6b4a` leaf, `#1a1712` admin night surface) with `12/12` contrast pairs passing.
- Groq AI is cleanly isolated as optional/advisory with strict JSON schema checks and offline fallback.
