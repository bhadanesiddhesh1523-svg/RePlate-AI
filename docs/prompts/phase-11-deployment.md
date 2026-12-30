# Phase 11 — Deployment and handover

Docs to read: `docs/ARCHITECTURE.md` §15–18, `docs/SAFETY_AND_COMPLIANCE.md` §6, `docs/adr/0002`, `0005`.

```
Prepare production deployment for the Next.js frontend, FastAPI backend, and Neon. Configure environment variables (names only in the repo), HTTPS, exact CORS origins, Google OAuth production origins and redirects, the Next.js rewrite to the backend, the external cron schedule for jobs, health checks, the migration procedure, backup and restore notes, logging, rate limits, and provider usage limits. Confirm demo data is not present in production and the seed script is blocked.
Write a deployment runbook and rollback plan. Run smoke tests against production. Do not claim production readiness until the checks pass, and do not enable real operation until the pilot gate in SAFETY_AND_COMPLIANCE.md is satisfied.
Gate: public app and API work; OAuth works on production origins; migrations apply safely; smoke tests pass; no secrets exposed.
```
