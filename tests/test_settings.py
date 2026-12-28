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


def test_bad_secret_is_not_printed(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("JWT_SECRET_KEY", "my-real-secret")
    with pytest.raises(ValidationError) as error:
        Settings(_env_file=None)
    assert "my-real-secret" not in str(error.value)


def test_prod_rejects_public_dev_secrets(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("JWT_SECRET_KEY", raising=False)
    monkeypatch.delenv("DEMO_PASSWORD", raising=False)
    monkeypatch.setenv("ENVIRONMENT", "prod")
    with pytest.raises(ValidationError, match="JWT_SECRET_KEY"):
        Settings(_env_file=None)
    monkeypatch.setenv("JWT_SECRET_KEY", "x" * 32)
    with pytest.raises(ValidationError, match="DEMO_PASSWORD"):
        Settings(_env_file=None)
    monkeypatch.setenv("DEMO_PASSWORD", "own-password")
    assert Settings(_env_file=None).environment == "prod"


def test_settings_are_cached() -> None:
    assert get_settings() is get_settings()
