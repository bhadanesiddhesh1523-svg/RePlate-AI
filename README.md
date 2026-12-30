# RescueBite AI

**Every Meal Matters.**

A deadline-aware food rescue coordination platform. Donors list surplus food with a declared last-consumption time; verified NGOs request it and are allocated quantities; volunteers collect it; every handover is recorded.

> **Status: pre-build.** This repository currently holds the specification only: product, design, architecture, data model, safety rules, test plan, and phase prompts. No application code exists yet. No partner organizations, approvals, or impact figures are claimed.

## Document map

| File | Purpose |
|---|---|
| `AGENTS.md` | Short, strict rules every coding assistant reads first |
| `CLAUDE.md` | Imports `AGENTS.md` for Claude Code |
| `docs/PRODUCT.md` | Positioning, personas, scope, MoSCoW, listing fields, metrics, demo data |
| `docs/DESIGN.md` | The "Dispatch Desk" identity: tokens, type, components, copy, banned list |
| `docs/ARCHITECTURE.md` | System design, auth flow, allocation, jobs, matching, env vars |
| `docs/DATA_MODEL.md` | Tables, constraints, invariants, indexes |
| `docs/STATE_MACHINES.md` | Listing, request, allocation, delivery, org, incident transitions |
| `docs/API_CONTRACT.md` | Endpoints, role access, errors, idempotency, rate limits |
| `docs/SAFETY_AND_COMPLIANCE.md` | Food-safety posture, declarations, incidents, privacy, pilot gate |
| `docs/AI_GUARDRAILS.md` | What Groq may and may not do; injection tests |
| `docs/TESTING.md` | Test pyramid, concurrency spec, acceptance criteria, UAT |
| `docs/ROADMAP.md` | Phases, gates, pending decisions, definition of done |
| `docs/adr/` | Architecture decision records |
| `docs/prompts/` | Copy-paste prompts: preamble + one file per phase + specialist prompts |
| `docs/research/` | Original R&D report (archived) and a list of what changed |

## Local development (Phase 1+)

Copy `.env.example` to `.env` in both `backend/` and `frontend/` before starting.

### Backend (FastAPI, Python 3.12+)
```bash
cd backend
python -m venv .venv
# Windows PowerShell: .venv\Scripts\Activate.ps1  |  macOS/Linux: source .venv/bin/activate
pip install -e ".[dev]"
uvicorn app.main:app --reload --port 8000
```
Verify: `curl http://127.0.0.1:8000/api/v1/health`

Backend checks:
```bash
cd backend
ruff check app scripts
mypy app
pytest
```

### Frontend (Next.js App Router, Node.js 22+)
```bash
cd frontend
npm install
npm run dev
```
The frontend proxies `/api/*` to `BACKEND_INTERNAL_URL` (default `http://127.0.0.1:8000`).

Generate TypeScript types from FastAPI's OpenAPI schema:
```bash
# With backend running:
cd frontend && npm run generate:types

# Or offline via exported schema:
cd backend && python scripts/export_openapi.py openapi.json
cd ../frontend && npm run generate:types:file
```

## Working with a coding assistant
1. Keep these files at the repository root.
2. Open a session in the repo (Claude Code reads `CLAUDE.md`, which imports `AGENTS.md`; Cursor/Windsurf can be pointed at `AGENTS.md`).
3. Paste `docs/prompts/00-preamble.md`, then one phase prompt. Start with `phase-00-orientation.md`.
4. Review, run, test, commit. Only then move to the next phase.
5. After every UI phase, run `docs/prompts/design-critique.md`.

## Principles
Reliable coordination first, AI second. Deterministic backend rules make critical decisions; AI drafts and explains, and people confirm. Be honest about what is demo data and what is unvalidated.

## Pilot honesty
Nashik is an assumed pilot area. Real operation requires partner consent, a food-safety and legal review, and operating procedures (see `docs/SAFETY_AND_COMPLIANCE.md`).
