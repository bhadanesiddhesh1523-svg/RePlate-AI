# Phase 1 — Repository and foundations

Docs to read: `docs/ARCHITECTURE.md`, `docs/API_CONTRACT.md`, `docs/adr/0001`, `0002`, `0007`.

```
Set up frontend/ (Next.js App Router, TypeScript, Tailwind, ESLint, next-intl with en/hi/mr scaffolding) and backend/ (FastAPI; modular app/ package with core, api/v1, services, repositories, policies, jobs, tests; settings with env validation; structured JSON logging; request IDs; CORS allowlist; /health and /ready).
Configure Next.js rewrites so /api/* proxies to FastAPI in development. Add an OpenAPI-to-TypeScript generation script. Add .env.example, .gitignore, a README section with separate run commands, fill in the Commands section of AGENTS.md, and a CI workflow for lint, type-check, and tests.
No domain features.
Gate: both apps run; /health responds; generated types compile; no secrets committed; instructions work on a clean checkout.
```
