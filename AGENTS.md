# AGENTS.md — RescueBite AI

> Short on purpose. Detail lives in `docs/`. If this file and a doc disagree, stop and ask.

## What this project is
RescueBite AI is a deadline-aware food rescue coordination platform linking donors (restaurants, hotels, canteens, caterers, event organizers), verified NGOs, volunteers, and admins. Pilot geography is Nashik, India — an assumption, not a partnership. Tagline: **Every Meal Matters.**

## Stack (fixed)
Next.js App Router + TypeScript + Tailwind + shadcn/ui · React Hook Form + Zod · TanStack Query · next-intl (en/hi/mr) · FastAPI + SQLAlchemy 2.x + Alembic · Neon PostgreSQL · Groq (backend only) · Leaflet + OpenStreetMap · Cloudinary or S3-compatible storage (decided in Phase 6).

## Read order
1. This file, fully.
2. `docs/ROADMAP.md` — find the current phase.
3. Only the docs that phase needs: `DESIGN.md` (any UI work), `ARCHITECTURE.md`, `DATA_MODEL.md`, `STATE_MACHINES.md`, `API_CONTRACT.md`, `SAFETY_AND_COMPLIANCE.md`, `AI_GUARDRAILS.md`, `TESTING.md`.
`docs/research/RND_REPORT.md` is archived background, not the source of truth.

## Product rules (never violate)
1. Never claim food is safe from an image or AI output. Safety rests on donor declarations and human accountability.
2. The donor-declared last-consumption time is enforced by the server. AI never sets, extends, or infers it.
3. Quantities, permissions, eligibility, and allocation are deterministic backend logic. AI is advisory and human-confirmed.
4. Core flows must work with Groq unavailable.
5. No fake partners, approvals, user counts, testimonials, or impact numbers. Seed data is labelled DEMO and the seed script refuses to run in production.
6. Keep posted / requested / allocated / collected / distributed quantities separate. Never relabel them as "meals".
7. Exact pickup addresses are revealed only to users with an accepted request or assignment.

## Engineering rules
- Modular monolith. FastAPI owns business logic; Next.js is presentation only.
- Layering: routes → services → repositories. Pure rules (transitions, eligibility, scoring, urgency) live in `policies/` with no I/O.
- Secrets only in backend env vars. Commit `.env.example`, never `.env`.
- Validate on the server even if the client validated. Authorize every protected operation from DB state, never from client-supplied roles.
- Store UTC `timestamptz`; display `Asia/Kolkata`. Never trust the device clock for deadlines.
- Allocation = one transaction + row lock + idempotency key. Test concurrency.
- Audit-log every critical transition (actor, before/after, request id).
- Verify SDK versions, model IDs, and config syntax against current official docs. If you cannot verify, say so in the report.

## Ask before you
Add a runtime dependency outside the fixed stack · add infrastructure · change a decision recorded in `docs/adr/` · delete files · start the next phase.

## Design rules
Follow `docs/DESIGN.md` exactly. Use its tokens; do not substitute fonts or colors. **Banned:** Inter/Geist as display face, centered hero + three equal cards, gradients or blobs, glassmorphism, icon-in-circle grids, emoji bullets, hype copy ("seamless", "empower", "revolutionize"), invented stats, uniform `rounded-2xl`, stacked drop shadows, stock imagery, KPI-card walls. Status never relies on color alone.

## Phase workflow
1. Inspect the repo. State in ≤10 lines what exists and what you will change.
2. Implement ONLY the current phase. Report earlier-phase problems; do not silently fix them.
3. Run lint, type-check, tests. Fix failures.
4. UI phases: screenshots at 375 / 768 / 1280, axe check, contrast check, banned-list audit.
5. Stop. Do not begin the next phase.

## Git
Conventional Commits. One branch per phase: `phase/NN-name`. Never commit with failing checks.

## Commands
- **Backend dev:** `cd backend && uvicorn app.main:app --reload --port 8000`
- **Backend test:** `cd backend && pytest`
- **Backend lint:** `cd backend && ruff check app scripts`
- **Backend typecheck:** `cd backend && mypy app`
- **Backend OpenAPI export:** `cd backend && python scripts/export_openapi.py openapi.json`
- **Frontend dev:** `cd frontend && npm run dev`
- **Frontend lint:** `cd frontend && npm run lint`
- **Frontend typecheck:** `cd frontend && npm run typecheck`
- **Frontend typegen:** `cd frontend && npm run generate:types` (or `npm run generate:types:file` after exporting `backend/openapi.json`)
- **Migrate:** `cd backend && alembic upgrade head`

## Report format (end of every phase)
What was implemented · Files changed · Commands run · Test results · Env var names needed (names only) · Manual verification steps · Known limitations · Acceptance criteria pass/fail.
