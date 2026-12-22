"""Application settings.

Every setting is read from the environment (12-factor). Nothing here reaches
out to a network or a database, so it is safe to import from tests.
"""

from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

AppEnv = Literal["development", "staging", "production"]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # --- application -------------------------------------------------------
    app_name: str = "smart-agent-api"
    app_env: AppEnv = "development"
    log_level: str = "INFO"
    log_format: Literal["json", "console"] = "json"
    api_base_url: str = "http://localhost:8000"
    db_schema: str = "sa_core"
    cors_default_origins: list[str] = Field(default_factory=lambda: ["http://localhost:3000"])

    # --- database ----------------------------------------------------------
    database_url: str
    database_direct_url: str | None = None
    db_pool_size: int = 10
    db_max_overflow: int = 10
    db_pool_timeout: int = 30
    db_echo: bool = False
    # Supabase requires TLS. Set true in any hosted environment.
    db_ssl: bool = True

    # --- redis -------------------------------------------------------------
    # Empty means the in-memory backend. Production refuses to start without it.
    redis_url: str | None = None
    redis_prefix: str = "sa"

    # --- auth --------------------------------------------------------------
    jwt_secret: str
    jwt_algorithm: str = "HS256"
    access_token_ttl_minutes: int = 30
    refresh_token_ttl_days: int = 14
    session_token_ttl_seconds: int = 1800
    api_key_hash_pepper: str
    visitor_hash_salt: str
    tenant_secrets_encryption_key: str | None = None
    # Secure flag on the refresh cookie. Off in development because http://localhost
    # cannot carry a Secure cookie, on in production because over plain http the token
    # would go out in the clear on every request.
    cookie_secure: bool = True
    # Minimum password length for signup. Login deliberately does not enforce it, so
    # an account created before this was raised can still sign in.
    password_min_length: int = 10
    # Self-serve signup is DEFERRED per the product spec: "we onboard them by hand".
    # Open registration hands out an `owner` tenant for any email with no
    # verification, so the default is off. Accounts are created by the agency through
    # scripts/bootstrap_tenant.py, which is auditable and rate-free.
    # On: clients self-serve (app.md onboarding is signup -> agent -> knowledge -> keys).
    # Only an internal deployment that wants the agency to provision every account
    # by hand should turn this off.
    signup_enabled: bool = True

    # --- llm ---------------------------------------------------------------
    llm_provider: Literal["groq", "openai", "gemini"] = "groq"
    llm_fallback_provider: Literal["groq", "openai", "gemini"] | None = None
    llm_fast_model: str = "openai/gpt-oss-20b"
    llm_strong_model: str = "openai/gpt-oss-120b"
    llm_fallback_model: str | None = None
    llm_temperature: float = 0.2
    llm_timeout_seconds: int = 30
    llm_max_retries: int = 2
    llm_cost_input_per_million: float = 0.15
    llm_cost_output_per_million: float = 0.60
    groq_api_key: str | None = None
    openai_api_key: str | None = None
    google_api_key: str | None = None

    # --- pinecone (P2) -----------------------------------------------------
    pinecone_api_key: str | None = None
    pinecone_index_name: str = "ai-buddy"
    pinecone_embed_model: str = "llama-text-embed-v2"
    pinecone_rerank_model: str = "bge-reranker-v2-m3"
    pinecone_dimension: int = 1024
    # Base URI for the RFC 7807 `type` field in error bodies. Left empty by default,
    # which makes every error use "about:blank" -- the value RFC 7807 defines for a
    # problem type that has no dereferenceable documentation. Set it to a real docs
    # URL only once those docs exist; a made-up domain in an API response is worse
    # than no link at all, because clients render it to end users.
    error_type_base_url: str = ""
    pinecone_namespace_prefix: str = "tenant_"

    # --- agent limits ------------------------------------------------------
    max_agent_steps: int = 6
    max_tokens_per_turn: int = 4000
    max_message_chars: int = 1000
    memory_last_n_turns: int = 8
    rerank_top_n: int = 5
    retrieval_top_k: int = 12
    semantic_cache_enabled: bool = True
    semantic_cache_similarity: float = 0.95
    semantic_cache_ttl_seconds: int = 86400
    tool_timeout_seconds: int = 6

    # --- rate limits and quotas -------------------------------------------
    rate_limit_per_ip_per_min: int = 60
    rate_limit_per_session_per_min: int = 30
    default_tenant_daily_token_budget: int = 20_000_000
    default_tenant_monthly_conversations: int = 1_000_000

    # --- feedback and retention -------------------------------------------
    feedback_idle_seconds: int = 60
    chat_retention_days: int = 90

    # --- observability -----------------------------------------------------
    langfuse_public_key: str | None = None
    langfuse_secret_key: str | None = None
    langfuse_host: str = "https://cloud.langfuse.com"
    sentry_dsn: str | None = None

    # --- transactional email (Resend) --------------------------------------
    app_base_url: str = "http://localhost:3000"
    resend_key: str | None = None
    resend_from_email: str = "Vovrik AI <onboarding@resend.dev>"
    otp_ttl_seconds: int = 600
    otp_resend_cooldown_seconds: int = 60
    otp_max_verify_attempts: int = 5
    password_reset_ttl_seconds: int = 900

    # --- meta whatsapp -----------------------------------------------------
    meta_app_id: str | None = None
    meta_app_secret: str | None = None
    meta_config_id: str | None = None
    meta_phone_number_id: str | None = None
    meta_access_token: str | None = None
    meta_verify_token: str | None = "smart_agent_verify_token_2026"

    # --- bootstrap ---------------------------------------------------------
    internal_admin_email: str | None = None
    internal_admin_password: str | None = None

    # ------------------------------------------------------------------
    # validators
    # ------------------------------------------------------------------
    @field_validator("cors_default_origins", mode="before")
    @classmethod
    def split_origins(cls, value: object) -> object:
        """Accept both a JSON array and a comma-separated string."""
        if isinstance(value, str):
            return [item.strip() for item in value.split(",") if item.strip()]
        return value

    @field_validator("database_url")
    @classmethod
    def require_async_driver(cls, value: str) -> str:
        if not value.startswith("postgresql+asyncpg://"):
            raise ValueError("DATABASE_URL must use the asyncpg driver: postgresql+asyncpg://...")
        return value

    @model_validator(mode="after")
    def check_production_invariants(self) -> Settings:
        """Fail fast on a misconfigured production deployment.

        A misconfigured prod process that boots is worse than one that refuses
        to start, so these are hard errors rather than warnings.
        """
        if self.app_env != "production":
            return self

        problems: list[str] = []
        if not self.redis_url:
            problems.append(
                "REDIS_URL is required in production (rate limits, session cache, job leases)"
            )
        if len(self.jwt_secret) < 32:
            problems.append("JWT_SECRET must be at least 32 characters in production")
        if len(self.api_key_hash_pepper) < 32:
            problems.append("API_KEY_HASH_PEPPER must be at least 32 characters in production")
        if self.llm_provider == "groq":
            problems.append("LLM_PROVIDER=groq is not allowed in production")
        if self.db_schema == "sa_core":
            problems.append("DB_SCHEMA must not be the development schema in production")

        key_for_provider = {
            "groq": self.groq_api_key,
            "openai": self.openai_api_key,
            "gemini": self.google_api_key,
        }
        if not key_for_provider[self.llm_provider]:
            problems.append(f"no API key configured for LLM_PROVIDER={self.llm_provider}")
        if self.llm_fallback_provider and not key_for_provider[self.llm_fallback_provider]:
            problems.append(
                f"no API key configured for LLM_FALLBACK_PROVIDER={self.llm_fallback_provider}"
            )

        if problems:
            raise ValueError("invalid production configuration: " + "; ".join(problems))
        return self

    # ------------------------------------------------------------------
    # derived helpers
    # ------------------------------------------------------------------
    @property
    def is_production(self) -> bool:
        return self.app_env == "production"

    @property
    def uses_in_memory_kv(self) -> bool:
        return not self.redis_url

    @property
    def tracing_enabled(self) -> bool:
        return bool(self.langfuse_public_key and self.langfuse_secret_key)

    @property
    def alembic_database_url(self) -> str:
        """Migrations need a synchronous driver, so they use the direct URL."""
        return self.database_direct_url or self.database_url


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]
