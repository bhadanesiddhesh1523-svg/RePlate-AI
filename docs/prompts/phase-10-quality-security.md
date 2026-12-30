# Phase 10 — Quality, security, user validation

Docs to read: `docs/TESTING.md`, `docs/SAFETY_AND_COMPLIANCE.md`, `docs/API_CONTRACT.md`.

```
Review the whole codebase and architecture against AGENTS.md and the docs. Add missing unit, integration, concurrency, end-to-end (donor → NGO → volunteer → admin), authorization, upload, rate-limit, and accessibility tests. Check for insecure secrets, unsafe logging, broad CORS, token storage problems, CSRF gaps, SQL injection, IDOR, mass assignment, and unvalidated state transitions. Add structured logs and a minimal error-monitoring plan. Prepare the manual UAT checklist for each role. Fix confirmed defects and report unresolved risks honestly.
Gate: critical security and workflow tests pass; no known blocker is hidden; the UAT checklist is executable. Do not start Phase 11.
```
