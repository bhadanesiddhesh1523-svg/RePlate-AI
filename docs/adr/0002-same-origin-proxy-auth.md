# ADR-0002: Same-origin proxy and cookie sessions

- **Status:** Accepted
- **Date:** 2026-12-21

## Context
The frontend is hosted on Vercel and the backend on a separate host. Cookie sessions across different registrable domains are exposed to third-party-cookie blocking and SameSite restrictions, which would break refresh flows.

## Decision
The browser talks only to the Next.js origin. Next.js rewrites /api/* to FastAPI. Sessions use HttpOnly, Secure, SameSite=Lax cookies with a double-submit CSRF header. Google verifies identity; RescueBite issues its own short-lived access token and rotating refresh token. No tokens in localStorage.

## Consequences
Reliable sessions across browsers and a smaller CORS surface. Adds one proxy hop and requires correct forwarding of Set-Cookie. A custom domain with subdomains is an acceptable alternative if the proxy proves limiting. Verify rewrite and cookie behavior on the chosen hosts in Phase 3 and Phase 11.
