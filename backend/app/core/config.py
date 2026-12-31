from functools import lru_cache
from typing import Literal

from pydantic import AliasChoices, Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded and validated from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=True,
    )

    APP_ENV: Literal["development", "test", "staging", "production"] = "development"
    APP_SECRET_KEY: str = Field(default="replace_me_dev_secret_key_min_32_chars", min_length=16)
    JWT_SIGNING_KEY: str = Field(
        default="replace_me_jwt_signing_key_min_32_chars",
        min_length=16,
        validation_alias=AliasChoices("JWT_SIGNING_KEY", "JWT_SECRET_KEY"),
    )
    JWT_ALGORITHM: Literal["HS256", "HS384", "HS512"] = "HS256"
    ACCESS_TOKEN_MINUTES: int = Field(default=15, ge=1, le=120)
    REFRESH_TOKEN_DAYS: int = Field(default=14, ge=1, le=90)
    OTP_HMAC_KEY: str = Field(default="replace_me_otp_hmac_key", min_length=8)
    CRON_SECRET: str = Field(default="replace_me_cron_secret", min_length=8)
    TRANSIT_BUFFER_MINUTES: int = Field(default=30, ge=5, le=240)
    RESERVATION_TTL_MINUTES: int = Field(default=30, ge=5, le=240)
    PREP_BUFFER_MINUTES: int = Field(default=15, ge=0, le=120)

    FRONTEND_ORIGIN: str = "http://localhost:3000"
    BACKEND_ORIGIN: str = "http://localhost:8000"

    DATABASE_URL: str = ""
    DATABASE_URL_DIRECT: str = ""

    GOOGLE_CLIENT_ID: str = ""
    GOOGLE_CLIENT_SECRET: str = ""
    GROQ_API_KEY: str = ""
    GROQ_TEXT_MODEL: str = ""
    GROQ_VISION_MODEL: str = ""
    GROQ_TIMEOUT_SECONDS: float = Field(default=15.0, ge=1.0, le=60.0)
    GROQ_MAX_RETRIES: int = Field(default=2, ge=0, le=5)
    AI_RATE_LIMIT_PER_MIN: int = Field(default=20, ge=1, le=200)
    AUTH_RATE_LIMIT_PER_MIN: int = Field(default=10, ge=1, le=500)
    UPLOAD_RATE_LIMIT_PER_MIN: int = Field(default=10, ge=1, le=500)
    API_RATE_LIMIT_PER_MIN: int = Field(default=120, ge=10, le=5000)
    TRUST_PROXY_HEADERS: bool = False
    ALLOW_DEMO_SEED: bool = False
    OBJECT_STORAGE_PROVIDER: str = ""
    OBJECT_STORAGE_CREDENTIALS: str = ""
    OBJECT_STORAGE_ENDPOINT: str = ""
    OBJECT_STORAGE_BUCKET: str = ""
    OBJECT_STORAGE_REGION: str = "auto"
    GEOCODING_PROVIDER: str = ""
    GEOCODING_USER_AGENT: str = "RePlateAI/0.1 (contact@replate.local)"
    EMAIL_PROVIDER_API_KEY: str = ""
    SENTRY_DSN: str = ""

    @model_validator(mode="after")
    def validate_production_secrets(self) -> "Settings":
        """Reject placeholder secrets and unsafe origins in staging/production."""
        if self.APP_ENV in ("staging", "production"):
            secret_min_lengths = (
                ("APP_SECRET_KEY", 32),
                ("JWT_SIGNING_KEY", 32),
                ("OTP_HMAC_KEY", 16),
                ("CRON_SECRET", 16),
            )
            for name, min_len in secret_min_lengths:
                value = getattr(self, name).strip()
                if not value or value.startswith("replace_me") or len(value) < min_len:
                    raise ValueError(
                        f"{name} must be set to a non-placeholder value "
                        f"(>={min_len} chars) in {self.APP_ENV}"
                    )
            if not self.DATABASE_URL.strip():
                raise ValueError(f"DATABASE_URL must be configured in {self.APP_ENV}")
            if not self.GOOGLE_CLIENT_ID.strip() or self.GOOGLE_CLIENT_ID.startswith("replace_me"):
                raise ValueError(f"GOOGLE_CLIENT_ID must be configured in {self.APP_ENV}")
            if self.ALLOW_DEMO_SEED:
                raise ValueError(f"ALLOW_DEMO_SEED cannot be enabled in {self.APP_ENV}")
            origins = self.cors_origins
            if not origins or "*" in origins:
                raise ValueError(
                    f"FRONTEND_ORIGIN must list explicit origins without '*' in {self.APP_ENV}"
                )
        if self.APP_ENV == "production":
            for origin in self.cors_origins:
                if not origin.startswith("https://"):
                    raise ValueError("FRONTEND_ORIGIN entries must use https:// in production")
                if "localhost" in origin or "127.0.0.1" in origin:
                    raise ValueError("FRONTEND_ORIGIN cannot reference localhost in production")
            if not self.BACKEND_ORIGIN.startswith("https://"):
                raise ValueError("BACKEND_ORIGIN must use https:// in production")
            if "localhost" in self.BACKEND_ORIGIN or "127.0.0.1" in self.BACKEND_ORIGIN:
                raise ValueError("BACKEND_ORIGIN cannot reference localhost in production")
        return self

    @property
    def configured_google_client_id(self) -> str | None:
        """Return trimmed Google OAuth client ID if configured with a real value."""
        value = self.GOOGLE_CLIENT_ID.strip()
        if not value or value.startswith("replace_me") or value.startswith("your_"):
            return None
        return value

    @property
    def google_auth_enabled(self) -> bool:
        """Return True when Google OAuth client ID is configured."""
        return self.configured_google_client_id is not None

    @property
    def cors_origins(self) -> list[str]:
        """Explicit CORS allowlist derived from configured origins."""
        origins = [origin.strip() for origin in self.FRONTEND_ORIGIN.split(",") if origin.strip()]
        return origins


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached validated application settings."""
    return Settings()
