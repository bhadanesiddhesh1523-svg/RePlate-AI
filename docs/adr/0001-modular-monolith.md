# ADR-0001: Modular monolith backend

- **Status:** Accepted
- **Date:** 2026-12-21

## Context
RescueBite AI is built by one developer and needs transactions across listings, requests, allocations, and audit logs. Microservices would add deployment, networking, and consistency overhead with no benefit at pilot scale.

## Decision
Use a single FastAPI application organized into modules (routes → services → repositories, with pure rules in policies/). Next.js is presentation only.

## Consequences
Simple deployment and local development; transactions stay in one process. Module boundaries must be enforced by convention and review. Splitting a module into a service later is possible but not planned.
