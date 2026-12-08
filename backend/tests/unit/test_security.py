"""Password hashing, tokens, the auth service and the credentials helper."""

from datetime import UTC, datetime, timedelta

import jwt
import pytest
from pydantic import SecretStr, ValidationError

from app.core.config import Settings
from app.core.exceptions import AdminDisabledError, InvalidCredentialsError
from app.core.security import (
    JWT_AUDIENCE,
    JWT_ISSUER,
    create_token,
    hash_password,
    read_token,
    verify_password,
)
from app.services.auth_service import AuthService
from app.tools.admin_credentials import build_lines, main
from tests.conftest import ADMIN_PASSWORD, ADMIN_USERNAME, JWT_SECRET

TTL = timedelta(minutes=30)


# ------------------------------------------------------------------ passwords


def test_hash_is_argon2_and_salted() -> None:
    first, second = hash_password("pw-123456789"), hash_password("pw-123456789")
    assert first.startswith("$argon2id$")
    assert first != second  # random salt


def test_verify_password(admin_password_hash: str) -> None:
    assert verify_password(admin_password_hash, ADMIN_PASSWORD)
    assert not verify_password(admin_password_hash, "wrong")
    assert not verify_password("not-a-hash", ADMIN_PASSWORD)


# ------------------------------------------------------------------ tokens


def test_token_round_trip() -> None:
    assert read_token(create_token("admin", JWT_SECRET, TTL), JWT_SECRET) == "admin"


def test_expired_token_is_rejected() -> None:
    old = datetime.now(UTC) - timedelta(hours=2)
    assert read_token(create_token("admin", JWT_SECRET, TTL, now=old), JWT_SECRET) is None


def test_token_signed_with_another_secret_is_rejected() -> None:
    assert read_token(create_token("admin", "z" * 40, TTL), JWT_SECRET) is None


def test_tampered_token_is_rejected() -> None:
    token = create_token("admin", JWT_SECRET, TTL)
    assert read_token(token[:-2] + "xx", JWT_SECRET) is None


def test_unsigned_alg_none_token_is_rejected() -> None:
    claims = {
        "sub": "admin",
        "role": "admin",
        "iss": JWT_ISSUER,
        "aud": JWT_AUDIENCE,
        "iat": datetime.now(UTC),
        "exp": datetime.now(UTC) + TTL,
    }
    forged = jwt.encode(claims, key=None, algorithm="none")  # type: ignore[arg-type]
    assert read_token(forged, JWT_SECRET) is None


@pytest.mark.parametrize("role", ["user", None])
def test_token_without_admin_role_is_rejected(role: str | None) -> None:
    claims = {
        "sub": "admin",
        "iss": JWT_ISSUER,
        "aud": JWT_AUDIENCE,
        "iat": datetime.now(UTC),
        "exp": datetime.now(UTC) + TTL,
    }
    if role:
        claims["role"] = role
    assert read_token(jwt.encode(claims, JWT_SECRET, algorithm="HS256"), JWT_SECRET) is None


# ------------------------------------------------------------------ auth service


@pytest.fixture
def auth(settings: Settings) -> AuthService:
    return AuthService(settings)


async def test_login_issues_a_valid_token(auth: AuthService) -> None:
    token = await auth.login(ADMIN_USERNAME, ADMIN_PASSWORD)
    assert auth.identify(token) == ADMIN_USERNAME


@pytest.mark.parametrize(
    ("username", "password"),
    [(ADMIN_USERNAME, "wrong"), ("someone", ADMIN_PASSWORD), ("", "")],
)
async def test_wrong_credentials(auth: AuthService, username: str, password: str) -> None:
    with pytest.raises(InvalidCredentialsError):
        await auth.login(username, password)


def test_identify_rejects_missing_or_bad_tokens(auth: AuthService) -> None:
    assert auth.identify(None) is None
    assert auth.identify("garbage") is None


async def test_disabled_admin() -> None:
    auth = AuthService(Settings(_env_file=None))
    assert auth.enabled is False
    assert auth.identify("anything") is None
    with pytest.raises(AdminDisabledError):
        await auth.login("admin", "pw")


# ------------------------------------------------------------------ settings


def test_admin_settings_are_all_or_nothing() -> None:
    with pytest.raises(ValidationError, match="together"):
        Settings(_env_file=None, admin_username="admin")


def test_production_requires_admin() -> None:
    with pytest.raises(ValidationError, match="required in production"):
        Settings(_env_file=None, environment="production")


def test_short_jwt_secret_is_rejected(admin_settings: dict[str, object]) -> None:
    with pytest.raises(ValidationError, match="at least 32"):
        Settings(_env_file=None, **{**admin_settings, "jwt_secret": "short"})  # type: ignore[arg-type]


def test_plain_password_instead_of_hash_is_rejected(admin_settings: dict[str, object]) -> None:
    with pytest.raises(ValidationError, match="argon2 hash"):
        Settings(_env_file=None, **{**admin_settings, "admin_password_hash": "hunter2"})  # type: ignore[arg-type]


def test_secrets_are_hidden_in_repr(settings: Settings) -> None:
    assert isinstance(settings.jwt_secret, SecretStr)
    assert JWT_SECRET not in repr(settings)


# ------------------------------------------------------------------ credentials helper


def test_build_lines_produce_valid_settings() -> None:
    lines = build_lines("boss", "a-long-password!")
    values = {k: v.strip("'") for k, v in (line.split("=", 1) for line in lines)}
    settings = Settings(
        _env_file=None,
        admin_username=values["APP_ADMIN_USERNAME"],
        admin_password_hash=values["APP_ADMIN_PASSWORD_HASH"],  # type: ignore[arg-type]
        jwt_secret=values["APP_JWT_SECRET"],  # type: ignore[arg-type]
    )
    assert settings.admin_enabled
    assert verify_password(values["APP_ADMIN_PASSWORD_HASH"], "a-long-password!")


def test_cli_happy_path() -> None:
    output: list[str] = []
    answers = iter(["a-long-password!", "a-long-password!"])
    code = main(ask=lambda _: "", ask_secret=lambda _: next(answers), out=output.append)
    assert code == 0
    assert output[-3].startswith("APP_ADMIN_USERNAME='admin'")
    assert all("a-long-password!" not in line for line in output)  # never echoed


@pytest.mark.parametrize(
    ("passwords", "message"),
    [(["short"], "too short"), (["a-long-password!", "different-pass!"], "don't match")],
)
def test_cli_rejects_bad_input(passwords: list[str], message: str) -> None:
    output: list[str] = []
    answers = iter(passwords)
    code = main(ask=lambda _: "boss", ask_secret=lambda _: next(answers), out=output.append)
    assert code == 1
    assert message in output[-1]
