"""Shared pytest configuration for Windows psycopg3 async and env loading."""

import asyncio
import os
import sys
from pathlib import Path

if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())


def _load_dotenv_test_url() -> None:
    """Populate DATABASE_URL_DIRECT from backend/.env only when not already set."""
    if os.environ.get("TEST_DATABASE_URL") or os.environ.get("DATABASE_URL_DIRECT"):
        return
    env_file = Path(__file__).resolve().parents[2] / ".env"
    if not env_file.is_file():
        return
    for raw_line in env_file.read_text(encoding="utf-8-sig").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, val = line.split("=", 1)
        key = key.strip()
        if key in ("TEST_DATABASE_URL", "DATABASE_URL_DIRECT") and val.strip():
            os.environ[key] = val.strip()


_load_dotenv_test_url()
