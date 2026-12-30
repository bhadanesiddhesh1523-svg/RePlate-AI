# ADR-0012: Groq model selection, structured output, and advisory boundary

- **Status:** Accepted
- **Date:** 2026-12-24

## Context
Phase 8 integrates Groq for three advisory capabilities (`docs/AI_GUARDRAILS.md`, `docs/ADR-0006`):
1. Multilingual help assistant (`en` / `hi` / `mr`) grounded in approved help content.
2. Listing draft assistant from donor notes or optional food image.
3. Plain-language explanation of backend-computed matching factors.

## Verified Groq Models & Modalities (checked 2026-12-24 via `console.groq.com/docs`)
- **Text & Structured Outputs (`console.groq.com/docs/models`, `/docs/structured-outputs`):**
  - `openai/gpt-oss-20b` (Production, 131,072 context window, supports `response_format` `json_schema` with `strict: true` constrained decoding).
  - `openai/gpt-oss-120b` (Production, 131,072 context window, `strict: true` `json_schema`).
  - `llama-3.3-70b-versatile` / `llama-3.1-8b-instant` (Production text, 131,072 context, `json_object` / best-effort `json_schema`).
- **Vision & Multimodal (`console.groq.com/docs/vision`):**
  - `qwen/qwen3.8-27b` (Preview tier, 131,072 context, up to 3 images / 20 MB per request, supports `json_object` / best-effort `json_schema`).

## Decision
- Configure models exclusively through environment variables (`GROQ_TEXT_MODEL`, `GROQ_VISION_MODEL`) in the backend `app/ai/` module; never expose `GROQ_API_KEY` to the frontend.
- Default `.env.example` text model to `openai/gpt-oss-20b` (uses `json_schema` with `strict: true` and `"additionalProperties": false`) and optional vision model to `qwen/qwen3.8-27b` (Preview; uses `json_object` + strict Pydantic allowlist validation). If `GROQ_VISION_MODEL` is unset, image requests fall back to notes/manual entry.
- Call Groq's OpenAI-compatible endpoint (`https://api.groq.com/openai/v1/chat/completions`) via `requests` (already in the fixed stack) with explicit timeouts, bounded retries (max 2 retries on `429`/`5xx`/timeout), per-user rate limiting (20/min/user returning `429` + `Retry-After`), PII stripping, and data-minimized telemetry (`ai_interaction_logs` stores latency/tokens/status only, never prompts or responses).
- When `GROQ_API_KEY` or `GROQ_TEXT_MODEL` is empty or Groq fails, deterministic offline fallbacks operate so all core RescueBite workflows remain unaffected.

## Consequences
- No new Python runtime dependency is required.
- Preview-tier vision model (`qwen/qwen3.8-27b`) can be swapped or disabled cleanly via `GROQ_VISION_MODEL` without code changes.
- Injected or unexpected keys in model output are always rejected/dropped by Pydantic `extra="forbid"` allowlisting, and AI never sets deadlines, certifies food safety, allocates, or alters quantities.
