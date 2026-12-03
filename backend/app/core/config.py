"""Application configuration loaded from environment variables / .env."""

from functools import lru_cache
from typing import Literal

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

Environment = Literal["development", "test", "staging", "production"]
SameSite = Literal["lax", "strict", "none"]


class Settings(BaseSettings):
    """Central application settings.

    Every value can be overridden through an environment variable of the same
    name (case-insensitive) or through the `.env` file next to `alembic.ini`.
    Secrets are never hardcoded here; `database_url` and `secret_key` have no
    defaults on purpose so the application refuses to start without them.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # --- Application metadata -------------------------------------------------
    app_name: str = "Tech Blog API"
    app_version: str = "2.0.0"
    description: str = "Backend API for the Tech Blog digital reading platform."
    api_v1_prefix: str = "/api/v1"
    service_name: str = "tech-blog-api"

    # --- Runtime --------------------------------------------------------------
    environment: Environment = "development"
    log_level: str = "INFO"

    # --- Database -------------------------------------------------------------
    database_url: str = Field(
        ...,
        description="SQLAlchemy database URL, e.g. postgresql+psycopg://user:pw@host:5432/db",
    )
    db_echo: bool = False
    db_pool_size: int = 5
    db_max_overflow: int = 10

    # --- Security -------------------------------------------------------------
    secret_key: str = Field(..., min_length=16)
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = Field(
        default=15, description="Short-lived access token TTL (spec: ~15 minutes)."
    )
    refresh_token_expire_days: int = Field(
        default=7, description="Refresh session TTL (spec: ~7 days)."
    )

    # --- Cookies --------------------------------------------------------------
    access_cookie_name: str = "aether_access_token"
    refresh_cookie_name: str = "aether_refresh_token"
    csrf_cookie_name: str = "aether_csrf_token"
    csrf_header_name: str = "X-CSRF-Token"
    # The refresh cookie is scoped to the auth endpoints: it never travels with
    # ordinary API calls, so an XSS-driven request cannot replay it elsewhere.
    refresh_cookie_path: str = "/api/v1/auth"
    # `None` => derive from the environment (secure everywhere but development).
    cookie_secure: bool | None = None
    cookie_samesite: SameSite = "lax"
    cookie_domain: str | None = None

    # --- Password policy ------------------------------------------------------
    password_min_length: int = 10
    password_max_length: int = 128

    # --- One-time token TTLs --------------------------------------------------
    email_verification_ttl_minutes: int = Field(default=5, ge=1, le=1440)
    password_reset_otp_ttl_minutes: int = 10
    password_reset_otp_max_attempts: int = 5
    password_reset_authorization_ttl_minutes: int = 10

    # --- Rate limiting (in-process sliding window) ----------------------------
    rate_limit_enabled: bool = True
    rate_limit_signin: int = 10  # per window
    rate_limit_signin_window_seconds: int = 60
    rate_limit_signup: int = 5
    rate_limit_signup_window_seconds: int = 900
    rate_limit_password_reset: int = 5
    rate_limit_password_reset_window_seconds: int = 900
    rate_limit_otp_verify: int = 10
    rate_limit_otp_verify_window_seconds: int = 300
    rate_limit_resend_verification: int = 3
    rate_limit_resend_verification_window_seconds: int = 900
    resend_verification_cooldown_seconds: int = Field(default=60, ge=0, le=3600)
    rate_limit_ai_metadata: int = 10
    rate_limit_ai_metadata_window_seconds: int = 300

    # --- AI (Groq + local embeddings) ----------------------------------------
    groq_api_key: str | None = Field(default=None, description="Backend-only Groq API key.")
    groq_api_base_url: str = "https://api.groq.com/openai/v1"
    groq_model: str = "openai/gpt-oss-20b"
    # Reasoning models (gpt-oss) spend part of this budget on hidden reasoning
    # before emitting JSON, so 1024 can truncate the answer and trip Groq's
    # strict JSON validation. 2048 leaves headroom for the full response.
    groq_max_tokens: int = 2048
    # Lower reasoning effort keeps latency and token use predictable; only sent
    # for models that support it (see `HttpGroqClient`).
    groq_reasoning_effort: Literal["low", "medium", "high"] | None = "low"
    groq_temperature: float = 0.3
    groq_timeout_seconds: float = 30.0
    groq_max_input_chars: int = 20_000
    embedding_provider: Literal["local"] = "local"
    embedding_model: str = "BAAI/bge-m3"
    embedding_dimension: int = Field(default=1024, ge=1)
    embedding_device: str = "auto"
    embedding_batch_size: int = Field(default=8, ge=1, le=128)
    embedding_enabled: bool = True

    # --- Email ----------------------------------------------------------------
    # `file` writes messages to `dev_mail_dir` (development adapter); `null`
    # discards them. A real SMTP/provider adapter plugs into the same interface.
    email_backend: Literal["file", "null", "smtp"] = "file"
    dev_mail_dir: str = ".devmail"
    email_from: str = "Tech Blog <no-reply@techblog.local>"
    smtp_host: str | None = None
    smtp_port: int = 587
    smtp_username: str | None = None
    smtp_password: str | None = None
    smtp_from_email: str | None = None
    smtp_from_name: str = "Tech Blog"
    smtp_use_tls: bool = True
    # Editorial inbox that receives contact-form notifications.
    contact_inbox: str = "editors@techblog.local"
    # Development convenience: include the one-time code in API responses so the
    # UI can be exercised without a mailbox. Never true outside development.
    expose_dev_codes: bool | None = None

    # --- CORS -----------------------------------------------------------------
    frontend_url: str = "http://localhost:5173"
    extra_cors_origins: list[str] = Field(default_factory=list)

    @field_validator("log_level")
    @classmethod
    def _upper_log_level(cls, value: str) -> str:
        return value.upper()

    @field_validator("frontend_url")
    @classmethod
    def _strip_trailing_slash(cls, value: str) -> str:
        return value.rstrip("/")

    @model_validator(mode="after")
    def _harden_production(self) -> "Settings":
        """Refuse cookie configurations that would be unsafe in production."""
        if self.environment == "production" and self.cookie_samesite == "none" and not self.secure_cookies:
            raise ValueError("SameSite=None cookies must also be Secure")
        return self

    @property
    def is_production(self) -> bool:
        return self.environment == "production"

    @property
    def is_test(self) -> bool:
        return self.environment == "test"

    @property
    def secure_cookies(self) -> bool:
        """`Secure` is forced on in production and off for plain-HTTP dev."""
        if self.cookie_secure is not None:
            return self.cookie_secure
        return self.is_production

    @property
    def expose_one_time_codes(self) -> bool:
        """Only a non-production, non-test deployment may echo codes to clients."""
        if self.expose_dev_codes is not None:
            return self.expose_dev_codes and not self.is_production
        return self.environment == "development"

    @property
    def groq_enabled(self) -> bool:
        """True only when a server-side Groq key has been configured."""
        return bool(self.groq_api_key and self.groq_api_key.strip())

    @property
    def access_token_expire_seconds(self) -> int:
        return self.access_token_expire_minutes * 60

    @property
    def refresh_token_expire_seconds(self) -> int:
        return self.refresh_token_expire_days * 24 * 60 * 60

    @property
    def allowed_origins(self) -> list[str]:
        """Explicit CORS origins — never a wildcard, because credentials are allowed.

        Development additionally trusts the local Vite dev server (both
        localhost spellings); production trusts only the configured frontend.
        """
        origins: list[str] = [self.frontend_url]

        if not self.is_production:
            origins.extend(
                ["http://localhost:5173", "http://127.0.0.1:5173"]
            )

        origins.extend(self.extra_cors_origins)

        # De-duplicate while keeping a deterministic order.
        return list(dict.fromkeys(origin for origin in origins if origin))


@lru_cache
def get_settings() -> Settings:
    """Return the cached settings instance."""
    return Settings()  # type: ignore[call-arg]
