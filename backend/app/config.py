"""Application settings, loaded from environment variables (see .env.example).

Business values (prices, limits, thresholds, free-period dates) do NOT live here:
they live in the database (`app_config`, `plans`, `plan_limits`) so they can be
changed without a redeploy. This module only holds infrastructure settings.
"""

from functools import lru_cache
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    environment: Literal["local", "test", "staging", "production"] = "local"
    log_level: str = "INFO"
    # Comma-separated list of allowed browser origins for CORS.
    cors_origins: str = Field(
        default="http://localhost:5173,http://localhost:4173,http://127.0.0.1:5173,http://127.0.0.1:4173"
    )

    # Supabase
    supabase_url: str = ""
    supabase_anon_key: str = ""
    supabase_service_role_key: str = ""
    supabase_jwt_secret: str = ""
    storage_bucket: str = "chapters"

    # Local/test only: allows dev sign-in tokens when running without live Supabase keys.
    # Ignored in staging and production.
    dev_auth_secret: str = ""

    # Fallback cap if DB app_config is not yet populated.
    default_max_upload_mb: int = 10

    # LLM provider (Phase 2). When llm_api_key is unset, FakeLLMClient is used in local/test.
    llm_provider: Literal["fake", "gemini"] = "fake"
    llm_api_key: str = ""
    llm_model: str = "gemini-2.5-flash"
    llm_max_input_chars: int = 45_000
    llm_max_output_tokens: int = 2048

    # Paystack (Phase 4). When unset, local/test stub mode is used.
    paystack_secret_key: str = ""
    paystack_public_key: str = ""
    frontend_url: str = "http://localhost:5173"

    # Formatly HTTP service (Phase 5, behind formatting_enabled flag).
    formatly_api_url: str = ""

    # Error tracking (Phase 8, optional Sentry DSN; PII is scrubbed before send).
    sentry_dsn: str = ""
    sentry_traces_sample_rate: float = 0.0

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def supabase_configured(self) -> bool:
        return bool(self.supabase_url.strip() and self.supabase_anon_key.strip())


def validate_production_settings(settings: Settings) -> None:
    """Fail loudly if required production settings are missing or unsafe."""
    if settings.environment != "production":
        return
    if not settings.supabase_configured:
        raise RuntimeError(
            "ENVIRONMENT=production requires SUPABASE_URL and SUPABASE_ANON_KEY; "
            "demo/dev auth cannot be used in production."
        )
    if settings.llm_provider == "fake":
        raise RuntimeError("LLM_PROVIDER=fake cannot be used when ENVIRONMENT=production.")
    if settings.llm_provider == "gemini" and not settings.llm_api_key.strip():
        raise RuntimeError("LLM_API_KEY must be set when ENVIRONMENT=production.")


@lru_cache
def get_settings() -> Settings:
    return Settings()
