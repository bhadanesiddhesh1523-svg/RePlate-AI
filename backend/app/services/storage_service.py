"""S3-compatible SigV4 presigned upload helper (stdlib only; ADR-0010)."""

import hashlib
import hmac
from dataclasses import dataclass
from datetime import UTC, datetime
from urllib.parse import quote, urlparse

from app.core.config import Settings

DEFAULT_UPLOAD_TTL_SECONDS = 300


@dataclass(frozen=True)
class PresignedUpload:
    storage_configured: bool
    upload_url: str | None
    upload_method: str | None
    upload_headers: dict[str, str]
    expires_in_seconds: int | None


def _sign(key: bytes, msg: str) -> bytes:
    return hmac.new(key, msg.encode("utf-8"), hashlib.sha256).digest()


def _signing_key(secret_key: str, date_stamp: str, region: str, service: str) -> bytes:
    k_date = _sign(f"AWS4{secret_key}".encode(), date_stamp)
    k_region = _sign(k_date, region)
    k_service = _sign(k_region, service)
    return _sign(k_service, "aws4_request")


def _parse_credentials(raw: str) -> tuple[str, str] | None:
    if ":" not in raw:
        return None
    access_key, secret_key = raw.split(":", 1)
    access_key = access_key.strip()
    secret_key = secret_key.strip()
    if not access_key or not secret_key:
        return None
    return access_key, secret_key


def generate_presigned_put(
    *,
    settings: Settings,
    storage_key: str,
    content_type: str,
    expires_in_seconds: int = DEFAULT_UPLOAD_TTL_SECONDS,
    now: datetime | None = None,
) -> PresignedUpload:
    """Return a presigned S3-compatible PUT URL, or an explicit unconfigured notice."""
    provider = settings.OBJECT_STORAGE_PROVIDER.strip().lower()
    creds = _parse_credentials(settings.OBJECT_STORAGE_CREDENTIALS)
    endpoint = settings.OBJECT_STORAGE_ENDPOINT.strip().rstrip("/")
    bucket = settings.OBJECT_STORAGE_BUCKET.strip().strip("/")
    region = settings.OBJECT_STORAGE_REGION.strip() or "auto"

    if provider not in ("s3", "r2", "s3_compatible") or creds is None or not endpoint or not bucket:
        return PresignedUpload(
            storage_configured=False,
            upload_url=None,
            upload_method=None,
            upload_headers={},
            expires_in_seconds=None,
        )

    access_key, secret_key = creds
    parsed = urlparse(endpoint)
    host = parsed.netloc
    scheme = parsed.scheme or "https"
    if settings.APP_ENV in ("staging", "production") and scheme != "https":
        return PresignedUpload(
            storage_configured=False,
            upload_url=None,
            upload_method=None,
            upload_headers={},
            expires_in_seconds=None,
        )
    base_path = parsed.path.rstrip("/")
    object_path = f"{base_path}/{bucket}/{quote(storage_key, safe='/')}"

    ts = (now or datetime.now(UTC)).astimezone(UTC)
    amz_date = ts.strftime("%Y%m%dT%H%M%SZ")
    date_stamp = ts.strftime("%Y%m%d")
    credential_scope = f"{date_stamp}/{region}/s3/aws4_request"

    query_params = {
        "X-Amz-Algorithm": "AWS4-HMAC-SHA256",
        "X-Amz-Credential": f"{access_key}/{credential_scope}",
        "X-Amz-Date": amz_date,
        "X-Amz-Expires": str(expires_in_seconds),
        "X-Amz-SignedHeaders": "content-type;host",
    }
    canonical_query = "&".join(
        f"{quote(k, safe='~')}={quote(v, safe='~')}"
        for k, v in sorted(query_params.items())
    )
    canonical_headers = f"content-type:{content_type}\nhost:{host}\n"
    canonical_request = "\n".join(
        [
            "PUT",
            object_path,
            canonical_query,
            canonical_headers,
            "content-type;host",
            "UNSIGNED-PAYLOAD",
        ]
    )
    string_to_sign = "\n".join(
        [
            "AWS4-HMAC-SHA256",
            amz_date,
            credential_scope,
            hashlib.sha256(canonical_request.encode("utf-8")).hexdigest(),
        ]
    )
    signature = hmac.new(
        _signing_key(secret_key, date_stamp, region, "s3"),
        string_to_sign.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()

    upload_url = f"{scheme}://{host}{object_path}?{canonical_query}&X-Amz-Signature={signature}"
    return PresignedUpload(
        storage_configured=True,
        upload_url=upload_url,
        upload_method="PUT",
        upload_headers={"Content-Type": content_type},
        expires_in_seconds=expires_in_seconds,
    )
