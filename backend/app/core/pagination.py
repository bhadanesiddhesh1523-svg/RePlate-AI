"""Opaque keyset cursor pagination helpers (no I/O)."""

import base64
import json
import uuid
from datetime import UTC, datetime

from app.core.errors import AppError


def encode_cursor(created_at: datetime, item_id: uuid.UUID) -> str:
    """Encode a (created_at, id) keyset position into a URL-safe opaque cursor."""
    ts = created_at if created_at.tzinfo is not None else created_at.replace(tzinfo=UTC)
    payload = json.dumps(
        {"t": ts.astimezone(UTC).isoformat(), "id": str(item_id)},
        separators=(",", ":"),
    ).encode("utf-8")
    return base64.urlsafe_b64encode(payload).decode("ascii").rstrip("=")


def decode_cursor(cursor: str) -> tuple[datetime, uuid.UUID]:
    """Decode and strictly validate an opaque cursor or raise AppError(422)."""
    raw = cursor.strip()
    if not raw or len(raw) > 256:
        raise AppError(
            code="INVALID_CURSOR",
            message="Pagination cursor is invalid.",
            status_code=422,
        )
    try:
        padded = raw + "=" * (-len(raw) % 4)
        data = json.loads(base64.urlsafe_b64decode(padded.encode("ascii")).decode("utf-8"))
        if not isinstance(data, dict) or set(data.keys()) != {"t", "id"}:
            raise ValueError("Unexpected cursor shape")
        ts = datetime.fromisoformat(str(data["t"]))
        if ts.tzinfo is None:
            ts = ts.replace(tzinfo=UTC)
        item_id = uuid.UUID(str(data["id"]))
        return ts.astimezone(UTC), item_id
    except (ValueError, TypeError, json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise AppError(
            code="INVALID_CURSOR",
            message="Pagination cursor is invalid.",
            status_code=422,
        ) from exc
