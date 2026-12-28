"""Application settings read from environment variables.

Step 2 keeps this deliberately simple (os.environ). In step 3 it becomes a
pydantic-settings model with validation.
"""

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    app_name: str
    jwt_secret_key: str
    jwt_algorithm: str
    access_token_expire_minutes: int
    demo_username: str
    demo_password: str


def get_settings() -> Settings:
    return Settings(
        app_name=os.environ.get("APP_NAME", "integration_platform"),
        jwt_secret_key=os.environ.get("JWT_SECRET_KEY", "dev-only-change-me-32-bytes-minimum!"),
        jwt_algorithm="HS256",
        access_token_expire_minutes=int(os.environ.get("ACCESS_TOKEN_EXPIRE_MINUTES", "30")),
        demo_username=os.environ.get("DEMO_USERNAME", "analyst"),
        demo_password=os.environ.get("DEMO_PASSWORD", "analyst-dev-password"),
    )
