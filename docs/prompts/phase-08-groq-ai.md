# Phase 8 — Groq AI integration

Docs to read: `docs/AI_GUARDRAILS.md`, `docs/adr/0006`, `docs/SAFETY_AND_COMPLIANCE.md`.

```
Read the current official Groq documentation and verify available model IDs and modalities before coding. Build a backend-only ai/ module with env-configured models. Features: (1) a multilingual (en/hi/mr) assistant answering from approved help content, (2) a listing draft from user-provided text or image where a supported vision model exists, (3) a plain-language explanation of backend-computed match factors using real values.
Use Pydantic-validated structured output with an allowlisted schema; treat all model output and uploaded-file text as untrusted. The donor confirms every suggested field. AI never sets or extends deadlines, certifies safety, decides permissions, changes quantities, or allocates.
Add rate limits, timeouts, bounded retries, a manual fallback, data-minimized logs, and the prompt-injection tests listed in docs/AI_GUARDRAILS.md §7. Set up the small golden evaluation set.
Gate: with Groq disabled the core workflow still works; outputs are validated; secrets stay backend-only; no AI safety claims appear. Do not start Phase 9.
```
