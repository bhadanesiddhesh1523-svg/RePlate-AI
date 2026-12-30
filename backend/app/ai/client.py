"""Backend-only Groq REST client with timeouts, bounded retries, and strict JSON parsing."""

import asyncio
import json
import time
from dataclasses import dataclass
from typing import Any

import requests

from app.core.config import Settings

GROQ_CHAT_COMPLETIONS_URL = "https://api.groq.com/openai/v1/chat/completions"


class GroqUnavailableError(Exception):
    """Raised when Groq is unconfigured, times out, rate-limits, or returns invalid output."""

    def __init__(self, reason: str, status_tag: str = "unavailable") -> None:
        super().__init__(reason)
        self.reason = reason
        self.status_tag = status_tag


@dataclass(frozen=True)
class GroqCompletionResult:
    data: dict[str, Any]
    model_id: str
    latency_ms: int
    prompt_tokens: int | None
    completion_tokens: int | None


def _supports_strict_json_schema(model_id: str) -> bool:
    """Only verified strict-schema models (e.g. openai/gpt-oss-*) use strict: true."""
    return model_id.strip().startswith("openai/gpt-oss")


def _post_groq_sync(
    *,
    api_key: str,
    payload: dict[str, Any],
    timeout_seconds: float,
    max_retries: int,
) -> dict[str, Any]:
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    last_err: Exception | None = None
    for attempt in range(max_retries + 1):
        try:
            resp = requests.post(
                GROQ_CHAT_COMPLETIONS_URL,
                headers=headers,
                json=payload,
                timeout=timeout_seconds,
            )
            if resp.status_code in (429, 500, 502, 503, 504):
                last_err = GroqUnavailableError(
                    f"Groq HTTP {resp.status_code}",
                    status_tag="rate_limited" if resp.status_code == 429 else "upstream_error",
                )
                if attempt < max_retries:
                    time.sleep(0.2 * (attempt + 1))
                    continue
                raise last_err
            if resp.status_code >= 400:
                raise GroqUnavailableError(
                    f"Groq client error {resp.status_code}",
                    status_tag="client_error",
                )
            body = resp.json()
            if not isinstance(body, dict):
                raise GroqUnavailableError("Non-object response from Groq", status_tag="invalid")
            return body
        except (requests.Timeout, requests.ConnectionError) as exc:
            last_err = GroqUnavailableError(str(exc), status_tag="timeout")
            if attempt < max_retries:
                time.sleep(0.2 * (attempt + 1))
                continue
            raise last_err from exc
    raise last_err or GroqUnavailableError("Groq request failed", status_tag="unavailable")


class GroqClient:
    """Thin async wrapper around Groq chat completions with strict structured outputs."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    @property
    def text_enabled(self) -> bool:
        return bool(self.settings.GROQ_API_KEY.strip() and self.settings.GROQ_TEXT_MODEL.strip())

    @property
    def vision_enabled(self) -> bool:
        return bool(self.settings.GROQ_API_KEY.strip() and self.settings.GROQ_VISION_MODEL.strip())

    async def complete_json(
        self,
        *,
        model_id: str,
        messages: list[dict[str, Any]],
        schema_name: str,
        json_schema: dict[str, Any],
        max_tokens: int = 500,
    ) -> GroqCompletionResult:
        if not self.settings.GROQ_API_KEY.strip() or not model_id.strip():
            raise GroqUnavailableError("Groq is not configured.", status_tag="unconfigured")

        response_format: dict[str, Any]
        if _supports_strict_json_schema(model_id):
            response_format = {
                "type": "json_schema",
                "json_schema": {
                    "name": schema_name,
                    "strict": True,
                    "schema": json_schema,
                },
            }
        else:
            response_format = {"type": "json_object"}

        payload: dict[str, Any] = {
            "model": model_id,
            "messages": messages,
            "temperature": 0.1,
            "max_tokens": max_tokens,
            "response_format": response_format,
        }

        started = time.monotonic()
        body = await asyncio.to_thread(
            _post_groq_sync,
            api_key=self.settings.GROQ_API_KEY.strip(),
            payload=payload,
            timeout_seconds=self.settings.GROQ_TIMEOUT_SECONDS,
            max_retries=self.settings.GROQ_MAX_RETRIES,
        )
        latency_ms = max(1, int((time.monotonic() - started) * 1000))

        choices = body.get("choices")
        if not isinstance(choices, list) or not choices:
            raise GroqUnavailableError("Empty choices from Groq", status_tag="invalid_json")
        content = choices[0].get("message", {}).get("content")
        if not isinstance(content, str):
            raise GroqUnavailableError("Missing message content", status_tag="invalid_json")

        try:
            parsed = json.loads(content)
        except json.JSONDecodeError as exc:
            raise GroqUnavailableError(
                "Malformed JSON from model", status_tag="invalid_json"
            ) from exc

        if not isinstance(parsed, dict):
            raise GroqUnavailableError("Expected JSON object from model", status_tag="invalid_json")

        raw_usage = body.get("usage")
        usage: dict[str, Any] = raw_usage if isinstance(raw_usage, dict) else {}
        return GroqCompletionResult(
            data=parsed,
            model_id=model_id,
            latency_ms=latency_ms,
            prompt_tokens=usage.get("prompt_tokens"),
            completion_tokens=usage.get("completion_tokens"),
        )
