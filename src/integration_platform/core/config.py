"""Application settings: environment variables and `.env`, validated by pydantic-settings."""

from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Every field is read from the environment variable of the same name (case-insensitive).

    A missing required variable or a wrong value stops the application at start-up, not on the
    first request that needs it.
    """

    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore", frozen=True
    )

    app_name: str = "integration_platform"
    environment: Literal["dev", "test", "prod"] = "dev"

    jwt_secret_key: SecretStr = Field(
        default=SecretStr("dev-only-change-me-32-bytes-minimum!"), min_length=32
    )
    jwt_algorithm: Literal["HS256"] = "HS256"
    access_token_expire_minutes: int = Field(default=30, ge=1, le=24 * 60)

    demo_username: str = "analyst"
    demo_password: SecretStr = SecretStr("analyst-dev-password")


@lru_cache
def get_settings() -> Settings:
    """Read settings once per process. Tests call ``get_settings.cache_clear()`` after changes."""
    return Settings()
