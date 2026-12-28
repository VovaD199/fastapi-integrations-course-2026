"""pydantic-settings: configuration is validated at start-up."""

import pytest
from pydantic import ValidationError

from integration_platform.core import Settings, get_settings


def test_reads_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ACCESS_TOKEN_EXPIRE_MINUTES", "15")
    monkeypatch.setenv("ENVIRONMENT", "test")
    settings = Settings(_env_file=None)
    assert settings.access_token_expire_minutes == 15
    assert settings.environment == "test"


@pytest.mark.parametrize(
    ("name", "value"),
    [
        ("JWT_SECRET_KEY", "too-short"),
        ("ACCESS_TOKEN_EXPIRE_MINUTES", "thirty"),
        ("ACCESS_TOKEN_EXPIRE_MINUTES", "0"),
        ("ENVIRONMENT", "staging"),
    ],
)
def test_bad_value_stops_start(monkeypatch: pytest.MonkeyPatch, name: str, value: str) -> None:
    monkeypatch.setenv(name, value)
    with pytest.raises(ValidationError):
        Settings(_env_file=None)


def test_secrets_are_hidden() -> None:
    settings = Settings(_env_file=None)
    assert "dev-only" not in repr(settings)
    assert settings.jwt_secret_key.get_secret_value().startswith("dev-only")


def test_settings_are_cached() -> None:
    assert get_settings() is get_settings()
