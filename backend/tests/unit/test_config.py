import pytest
from pydantic import ValidationError

from app.core.config import Settings


def test_defaults_are_safe() -> None:
    settings = Settings(_env_file=None)
    assert settings.environment == "development"
    assert "*" not in settings.cors_origins
    assert settings.is_production is False


def test_wildcard_origin_rejected_in_production() -> None:
    with pytest.raises(ValidationError, match="explicit origins"):
        Settings(_env_file=None, environment="production", cors_origins=["*"])


def test_wildcard_origin_allowed_outside_production() -> None:
    settings = Settings(_env_file=None, environment="development", cors_origins=["*"])
    assert settings.cors_origins == ["*"]


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ('["http://a.test", "http://b.test"]', ["http://a.test", "http://b.test"]),
        ("http://a.test, http://b.test", ["http://a.test", "http://b.test"]),
    ],
)
def test_origins_parsed_from_env(
    monkeypatch: pytest.MonkeyPatch, raw: str, expected: list[str]
) -> None:
    monkeypatch.setenv("APP_CORS_ORIGINS", raw)
    assert Settings(_env_file=None).cors_origins == expected


def test_invalid_environment_fails_fast(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("APP_ENVIRONMENT", "staging-ish")
    with pytest.raises(ValidationError):
        Settings(_env_file=None)
