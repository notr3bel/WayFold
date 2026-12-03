from functools import lru_cache
from typing import Literal
from urllib.parse import urlparse

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Centralized application configuration loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )

    ENVIRONMENT: Literal["development", "test", "staging", "production"] = "development"
    APP_NAME: str = "Wayfold API"
    APP_VERSION: str = "0.1.0"
    API_V1_PREFIX: str = "/api/v1"
    LOG_LEVEL: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"

    # Database
    DATABASE_URL: str | None = Field(
        default=None,
        description="Async SQLAlchemy database URL for migrations/admin (postgresql+asyncpg://...)",
    )
    RUNTIME_DATABASE_URL: str | None = Field(
        default=None,
        description="Least-privilege runtime database URL (required in production)",
    )
    DB_POOL_SIZE: int = Field(default=10, ge=1, le=100)
    DB_MAX_OVERFLOW: int = Field(default=20, ge=0, le=100)
    DB_ECHO: bool = False
    DB_DISABLE_PREPARED_STATEMENTS: bool | None = Field(
        default=None,
        description=(
            "Disable asyncpg prepared statement cache (required for PgBouncer transaction mode)"
        ),
    )

    # Supabase Auth
    SUPABASE_URL: str = Field(..., description="Supabase project base URL")
    SUPABASE_JWT_SECRET: str | None = Field(
        default=None,
        description="Legacy Supabase JWT secret (HS256 only when explicitly enabled)",
    )
    SUPABASE_JWKS_URL: str | None = Field(
        default=None,
        description="Optional explicit JWKS URL for asymmetric JWT verification",
    )
    SUPABASE_JWT_AUDIENCE: str = "authenticated"
    SUPABASE_JWT_ALLOWED_ALGORITHMS: list[str] = Field(
        default_factory=lambda: ["ES256", "RS256"],
        description="Explicitly allowed JWT signing algorithms",
    )

    # Security & Networking
    CORS_ORIGINS: list[str] = Field(default_factory=lambda: ["http://localhost:3000"])
    MAX_REQUEST_BODY_BYTES: int = Field(default=1_048_576, ge=1024)
    RATE_LIMIT_REQUESTS: int = Field(default=120, ge=1)
    SENSITIVE_RATE_LIMIT_REQUESTS: int = Field(default=30, ge=1)
    RATE_LIMIT_WINDOW_SECONDS: int = Field(default=60, ge=1)
    RATE_LIMIT_MAX_CLIENTS: int = Field(default=10_000, ge=100)

    # OpenAPI docs: enabled in development/test, disabled by default in production
    ENABLE_DOCS: bool | None = None

    # Gemini Intent Compiler (Milestone 2)
    GEMINI_API_KEY: str | None = Field(
        default=None,
        description="Google Gemini API key (backend-only, never exposed to frontend)",
    )
    GEMINI_MODEL: str = Field(default="gemini-flash-lite-latest")
    GEMINI_TIMEOUT_SECONDS: float = Field(default=15.0, ge=1.0, le=60.0)
    GEMINI_MAX_RETRIES: int = Field(default=2, ge=0, le=5)
    GEMINI_MAX_OUTPUT_TOKENS: int = Field(default=1024, ge=128, le=4096)
    GEMINI_MAX_CONCURRENCY: int = Field(default=10, ge=1, le=50)
    INTENT_MAX_LENGTH: int = Field(default=500, ge=50, le=2000)
    WORKFLOW_MAX_STEPS: int = Field(default=12, ge=1, le=30)
    WORKFLOW_MAX_EDGES: int = Field(default=32, ge=1, le=100)
    WORKFLOW_DEFAULT_TIMEZONE: str = Field(default="UTC")

    # Workflow Execution Engine (Milestone 3)
    EXECUTION_MAX_CONCURRENCY: int = Field(default=3, ge=1, le=10)
    ACTION_TIMEOUT_SECONDS: float = Field(default=10.0, ge=1.0, le=60.0)
    WORKFLOW_EXECUTION_TIMEOUT_SECONDS: float = Field(default=30.0, ge=5.0, le=120.0)
    PLAN_TTL_HOURS: int = Field(default=24, ge=1, le=168)

    # Recovery, Durable Execution & Demo Fault Injection (Milestone 5)
    RETRY_MAX_ATTEMPTS: int = Field(default=3, ge=1, le=5)
    RETRY_INITIAL_BACKOFF_MS: int = Field(default=250, ge=10, le=5000)
    RETRY_BACKOFF_MULTIPLIER: float = Field(default=2.0, ge=1.0, le=4.0)
    RETRY_MAX_BACKOFF_MS: int = Field(default=2000, ge=50, le=10000)
    RETRY_MAX_JITTER_MS: int = Field(default=100, ge=0, le=1000)
    EXECUTION_LEASE_SECONDS: int = Field(default=45, ge=5, le=300)
    CHECKPOINT_FRESHNESS_SECONDS: int = Field(default=3600, ge=60, le=86400)
    ENABLE_DEMO_FAILURE_INJECTION: bool = False
    DEMO_ORGANIZATION_SLUG: str = Field(default="spectov-ops")

    @field_validator("SUPABASE_URL")
    @classmethod
    def normalize_supabase_url(cls, v: str) -> str:
        return v.rstrip("/")

    @field_validator("CORS_ORIGINS")
    @classmethod
    def validate_cors_origins(cls, v: list[str]) -> list[str]:
        for origin in v:
            if origin == "*":
                raise ValueError("Wildcard '*' is not allowed in CORS_ORIGINS")
        return v

    @field_validator("SUPABASE_JWT_ALLOWED_ALGORITHMS")
    @classmethod
    def validate_allowed_algorithms(cls, v: list[str]) -> list[str]:
        supported = {"ES256", "RS256", "HS256"}
        for alg in v:
            if alg not in supported:
                raise ValueError(f"Unsupported JWT algorithm '{alg}'. Allowed: {sorted(supported)}")
        if not v:
            raise ValueError("SUPABASE_JWT_ALLOWED_ALGORITHMS cannot be empty")
        return v

    @model_validator(mode="after")
    def validate_database_urls(self) -> "Settings":
        if self.ENVIRONMENT == "production":
            if not self.RUNTIME_DATABASE_URL:
                raise ValueError(
                    "RUNTIME_DATABASE_URL must be configured in production; "
                    "refusing to fall back to privileged DATABASE_URL."
                )
            parsed_user = (urlparse(self.RUNTIME_DATABASE_URL).username or "").split(".")[0].lower()
            if parsed_user in {"postgres", "supabase_admin", "rdsadmin"}:
                raise ValueError(
                    f"RUNTIME_DATABASE_URL cannot use privileged role '{parsed_user}' in production."
                )
            if self.ENABLE_DEMO_FAILURE_INJECTION:
                raise ValueError("ENABLE_DEMO_FAILURE_INJECTION cannot be enabled in production.")
        if not self.RUNTIME_DATABASE_URL and not self.DATABASE_URL:
            raise ValueError("Either RUNTIME_DATABASE_URL or DATABASE_URL must be configured.")
        return self

    @property
    def runtime_database_url(self) -> str:
        if self.RUNTIME_DATABASE_URL:
            return self.RUNTIME_DATABASE_URL
        if self.ENVIRONMENT == "production":
            raise ValueError("RUNTIME_DATABASE_URL is required in production.")
        assert self.DATABASE_URL is not None
        return self.DATABASE_URL

    @property
    def use_pgbouncer_compat(self) -> bool:
        url = self.runtime_database_url
        if self.DB_DISABLE_PREPARED_STATEMENTS is not None:
            return self.DB_DISABLE_PREPARED_STATEMENTS
        return ":6543/" in url or "pooler.supabase.com" in url

    @property
    def docs_enabled(self) -> bool:
        if self.ENABLE_DOCS is not None:
            return self.ENABLE_DOCS
        return self.ENVIRONMENT in ("development", "test")

    @property
    def jwt_issuer(self) -> str:
        return f"{self.SUPABASE_URL}/auth/v1"

    @property
    def jwks_url(self) -> str:
        if self.SUPABASE_JWKS_URL:
            return self.SUPABASE_JWKS_URL
        return f"{self.SUPABASE_URL}/auth/v1/.well-known/jwks.json"


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings instance."""
    return Settings()  # type: ignore[call-arg]
