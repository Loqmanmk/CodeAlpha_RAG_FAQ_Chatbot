from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.core.security import hash_password
from app.main import create_app

ADMIN_USERNAME = "admin"
ADMIN_PASSWORD = "correct-horse-battery-staple"
JWT_SECRET = "test-secret-" + "x" * 40


@pytest.fixture(autouse=True)
def isolated_database(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Every test gets its own SQLite file: never the real /data database."""
    path = tmp_path / "faqs.db"
    monkeypatch.setenv("APP_DATABASE_URL", f"sqlite:///{path}")
    return path


@pytest.fixture(scope="session")
def admin_password_hash() -> str:
    # argon2 is slow by design: hash once per test session.
    return hash_password(ADMIN_PASSWORD)


@pytest.fixture
def admin_settings(admin_password_hash: str) -> dict[str, object]:
    """Keyword arguments that enable the admin panel in a Settings object."""
    return {
        "admin_username": ADMIN_USERNAME,
        "admin_password_hash": admin_password_hash,
        "jwt_secret": JWT_SECRET,
        "cookie_secure": False,  # the test client talks plain HTTP
    }


@pytest.fixture
def settings(admin_settings: dict[str, object]) -> Settings:
    return Settings(
        _env_file=None,
        environment="test",
        cors_origins=["http://localhost:5173"],
        rate_limit_default="1000/minute",
        rate_limit_login="1000/minute",
        **admin_settings,  # type: ignore[arg-type]
    )


@pytest.fixture
def app(settings: Settings) -> FastAPI:
    return create_app(settings)


@pytest.fixture
def client(app: FastAPI) -> Iterator[TestClient]:
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def admin_client(client: TestClient) -> TestClient:
    """A client with a signed-in admin session cookie."""
    response = client.post(
        "/api/v1/auth/login", json={"username": ADMIN_USERNAME, "password": ADMIN_PASSWORD}
    )
    assert response.status_code == 204, response.text
    return client
