"""Application settings: environment variables and `.env`, validated by pydantic-settings."""

from functools import lru_cache
from typing import Literal, Self

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# Public values from the repository: fine on a laptop, forbidden in prod.
DEV_JWT_SECRET = "dev-only-change-me-32-bytes-minimum!"
DEV_PASSWORD = "analyst-dev-password"


class Settings(BaseSettings):
    """Every field is read from the environment variable of the same name (case-insensitive).

    A wrong value stops the application at start-up, not on the first request that needs it.
    Defaults are for local development; with ENVIRONMENT=prod the dev secrets are rejected.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        frozen=True,
        hide_input_in_errors=True,  # otherwise a too short secret is printed in the error
    )

    app_name: str = "integration_platform"
    environment: Literal["dev", "test", "prod"] = "dev"

    jwt_secret_key: SecretStr = Field(default=SecretStr(DEV_JWT_SECRET), min_length=32)
    jwt_algorithm: Literal["HS256"] = "HS256"
    access_token_expire_minutes: int = Field(default=30, ge=1, le=24 * 60)

    demo_username: str = "analyst"
    demo_password: SecretStr = SecretStr(DEV_PASSWORD)

    @model_validator(mode="after")
    def no_dev_secrets_in_prod(self) -> Self:
        if self.environment == "prod":
            if self.jwt_secret_key.get_secret_value() == DEV_JWT_SECRET:
                raise ValueError("JWT_SECRET_KEY: the dev value is public, set your own in prod")
            if self.demo_password.get_secret_value() == DEV_PASSWORD:
                raise ValueError("DEMO_PASSWORD: the dev value is public, set your own in prod")
        return self


@lru_cache
def get_settings() -> Settings:
    """Read settings once per process. Tests call ``get_settings.cache_clear()`` after changes."""
    return Settings()
