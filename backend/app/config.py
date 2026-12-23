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
    cors_origins: str = Field(default="http://localhost:5173")

    # Supabase (used from Phase 1)
    supabase_url: str = ""
    supabase_anon_key: str = ""
    supabase_service_role_key: str = ""

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
