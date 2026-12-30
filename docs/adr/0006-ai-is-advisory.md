# ADR-0006: AI is advisory only

- **Status:** Accepted
- **Date:** 2026-12-21

## Context
LLMs can hallucinate and are vulnerable to prompt injection. Food safety, quantities, permissions, and allocation are high-stakes.

## Decision
Groq assists with drafting, translation-aware help, and explaining backend-computed scores. All eligibility, quantity, deadline, and allocation decisions are deterministic server logic with human confirmation. Output is schema-validated and field-allowlisted. The product never states or implies AI-certified food safety.

## Consequences
Lower risk and an explainable system. Some AI convenience is deliberately withheld. The core workflow must function with Groq disabled.
