# ROADMAP.md — RescueBite AI

Last updated: 2026-12-24 · Paste one phase prompt at a time (`docs/prompts/`). Review, run, test, commit, then continue. Do not skip ahead.

## Phases
| Phase | Name | Deliverable | Gate | Status |
|---|---|---|---|---|
| 0 | Orientation | Architecture summary + Phase 1 plan (no code changes) | Summary matches the docs | Done |
| 1 | Foundations | `frontend/` + `backend/` skeletons, i18n scaffold, env validation, health, CI, type generation | Apps run; `/health` ok; no secrets committed | Done |
| 1B | Design foundation | Tokens, fonts, base styles, core components, dev-only `/styleguide` | Matches `DESIGN.md`; contrast + axe pass; no overflow at 375 px | Done (Playwright browser run pending) |
| 2 | Database | Neon + SQLAlchemy + Alembic; full schema; constraint tests | Migrations from empty DB; invariants enforced | Done (Neon `0001_initial_schema`) |
| 3 | Auth & RBAC | Google sign-in, app JWT, refresh rotation, CSRF, role/membership deps | Login works; reuse detected; role bypass blocked | Done (live Google OAuth creds pending) |
| 4 | App shell | Responsive role-aware shell, language switch, night surface for admin | Keyboard/focus ok; screenshots at 3 widths | Done (Playwright browser run pending) |
| 5 | Onboarding & dashboards | Orgs, membership, verification, admin queue, four dashboards | Unverified NGO cannot request; approvals audited | Done |
| 6 | Donation & allocation core | Listings, uploads, browse, requests, accept (atomic), release, expiry | 50-way concurrency test passes; idempotency works | Done (legal field sign-off pending) |
| 7 | Location & delivery | Coarse/exact location, distance search, volunteers, deliveries, OTP/QR, map | Invalid transitions rejected; tokens hashed/single-use | Done |
| 8 | Groq AI | Assistant, listing draft, match explanations, guardrails | Groq off = core works; outputs validated | Done (`openai/gpt-oss-20b` verified live) |
| 9 | Escalation & analytics | Cron jobs, escalation, alternates, verified analytics | Jobs idempotent; no notification spam | Done (dedupe fix verified on Neon) |
| 10 | Quality & security | Review, missing tests, UAT checklist | Critical tests pass; risks reported honestly | Done (`docs/UAT_CHECKLIST.md`; see `PROGRESS.md` caveats) |
| 11 | Deployment | Production setup, runbook, rollback, smoke tests | Prod works incl. OAuth; no secrets exposed | Not Started |

## Pending decisions
Object storage provider (6) · email provider (5/9) · geocoding and map-tile policy (7) · PostGIS availability (7) · Groq model IDs (8) · reservation TTL and travel/transit buffers (6) · cron mechanism and backend host (9/11) · final required listing fields after legal review (6).

## Portfolio layer (add during Phases 5–11)
`/demo` mode with labelled data · case-study page (problem, decisions, architecture diagram, what was validated vs. assumed) · ADRs in the repo · short screen recording of the donor → NGO → volunteer flow.

## Definition of done (MVP is demonstrable only when)
- All four roles sign in and are restricted appropriately.
- A donor publishes a structured surplus listing.
- An approved NGO discovers and requests it.
- Allocation is transactionally safe under concurrency.
- A verified volunteer is assigned and confirms pickup and drop-off.
- Expiry and states are enforced server-side.
- Critical actions produce audit events.
- Notifications work, or show a clear configured/unconfigured state.
- Groq assistance is optional, validated, rate-limited, and never a safety authority.
- Meaningful tests plus setup and deployment instructions exist.
- User research and operational limitations are documented honestly.
- No fake partnerships, safety approvals, user counts, or impact figures appear anywhere.

## Change control
If a decision changes, update the relevant doc and ADR first, then code. Do not keep conflicting assumptions.

**Guiding principle:** build trust, traceability, and reliable coordination first. Add AI only where it measurably reduces user effort or improves decision support.
