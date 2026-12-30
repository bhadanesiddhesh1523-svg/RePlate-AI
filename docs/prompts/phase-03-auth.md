# Phase 3 — Google sign-in, application session, RBAC

Docs to read: `docs/ARCHITECTURE.md` §4–5, `docs/API_CONTRACT.md`, `docs/adr/0002`.

```
Implement Google sign-in with the current official Google Identity Services flow for web. Verify credentials on the backend with Google's official library (signature, issuer, audience, expiry, email_verified). Link users by the stable Google subject.
Issue a 15-minute access token and a rotating refresh token (store hashes only, with a family id for reuse detection). Use HttpOnly, Secure, SameSite=Lax cookies through the same-origin proxy, with a CSRF header check. Support rotation, revocation, and logout. No tokens in localStorage.
Authorization dependencies derive from membership, org type, and the admin flag in the database, never from client-supplied roles.
Tests: invalid or expired credentials, refresh reuse detection, role bypass, CSRF, CORS.
Gate: login works with test credentials; refresh rotation works; role bypass is blocked. Do not start Phase 4.
```
