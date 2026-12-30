import contextvars
import json
import logging
import re
from datetime import UTC, datetime
from typing import Any

request_id_ctx: contextvars.ContextVar[str] = contextvars.ContextVar("request_id", default="")

_REDACTION_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"(?i)(bearer\s+)[A-Za-z0-9._\-]+"), r"\1[REDACTED]"),
    (re.compile(r"eyJ[A-Za-z0-9_\-]+\.[A-Za-z0-9_\-]+\.[A-Za-z0-9_\-]+"), "[REDACTED_JWT]"),
    (
        re.compile(
            r"(?i)(rb_access|rb_refresh|rb_csrf|x-cron-secret|x-csrf-token|authorization|"
            r"api_key|groq_api_key|password|secret|otp_code|qr_token)"
            r"([\"']?\s*[:=]\s*[\"']?)([^\s\"',;&]+)"
        ),
        r"\1\2[REDACTED]",
    ),
    (re.compile(r"gsk_[A-Za-z0-9_\-]{10,}"), "[REDACTED_GROQ_KEY]"),
    (re.compile(r"(?i)(postgres(?:ql)?(?:\+\w+)?://[^:\s]+:)([^@\s]+)(@)"), r"\1[REDACTED]\3"),
)


def redact_sensitive(text: str) -> str:
    """Redact tokens, cookies, API keys, passwords, and DB credentials from log strings."""
    cleaned = text
    for pattern, repl in _REDACTION_PATTERNS:
        cleaned = pattern.sub(repl, cleaned)
    return cleaned


class JsonFormatter(logging.Formatter):
    """Structured JSON log formatter with request_id and secret redaction."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp": datetime.now(UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": redact_sensitive(record.getMessage()),
            "request_id": request_id_ctx.get() or None,
        }
        for key in ("method", "path", "status_code", "duration_ms"):
            val = getattr(record, key, None)
            if val is not None:
                payload[key] = val
        if record.exc_info:
            payload["exception"] = redact_sensitive(self.formatException(record.exc_info))
        return json.dumps(payload, default=str)


def configure_logging(level: str = "INFO") -> None:
    """Configure root logger for structured JSON output."""
    handler = logging.StreamHandler()
    handler.setFormatter(JsonFormatter())
    root = logging.getLogger()
    root.handlers.clear()
    root.addHandler(handler)
    root.setLevel(level)
