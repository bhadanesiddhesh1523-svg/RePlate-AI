"""Cryptographic helpers for single-use OTP (HMAC) and 128-bit QR handover tokens."""

import hashlib
import hmac
import secrets
import uuid


def generate_otp_code() -> str:
    """Return a cryptographically random 6-digit handover OTP."""
    return f"{secrets.randbelow(1_000_000):06d}"


def make_otp_hmac(
    *,
    otp_code: str,
    delivery_id: uuid.UUID,
    stage: str,
    hmac_key: str,
    salt: str | None = None,
) -> str:
    """Compute per-delivery salted HMAC-SHA256 stored as '<salt>$<hex>'."""
    token_salt = salt or secrets.token_hex(8)
    msg = f"{delivery_id}:{stage}:{token_salt}:{otp_code}".encode()
    digest = hmac.new(hmac_key.encode("utf-8"), msg, hashlib.sha256).hexdigest()
    return f"{token_salt}${digest}"


def verify_otp_hmac(
    *,
    otp_code: str,
    stored_otp_hmac: str,
    delivery_id: uuid.UUID,
    stage: str,
    hmac_key: str,
) -> bool:
    """Constant-time verification of a 6-digit OTP against stored '<salt>$<hex>'."""
    if "$" not in stored_otp_hmac:
        return False
    salt, _ = stored_otp_hmac.split("$", 1)
    expected = make_otp_hmac(
        otp_code=otp_code.strip(),
        delivery_id=delivery_id,
        stage=stage,
        hmac_key=hmac_key,
        salt=salt,
    )
    return hmac.compare_digest(stored_otp_hmac, expected)


def generate_qr_token() -> str:
    """Generate a random 128-bit (16-byte) URL-safe QR handover token."""
    return secrets.token_urlsafe(16)


def hash_qr_token(raw_qr_token: str) -> str:
    """Return SHA-256 hex digest of a raw QR handover token."""
    return hashlib.sha256(raw_qr_token.strip().encode("utf-8")).hexdigest()
