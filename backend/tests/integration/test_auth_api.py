"""Admin sign-in over HTTP: cookie flags, session check, sign-out, throttling."""

from fastapi.testclient import TestClient

from app.api.deps import SESSION_COOKIE
from app.core.config import Settings
from app.main import create_app
from tests.conftest import ADMIN_PASSWORD, ADMIN_USERNAME

API = "/api/v1/auth"
GOOD = {"username": ADMIN_USERNAME, "password": ADMIN_PASSWORD}


def test_login_sets_a_hardened_session_cookie(client: TestClient) -> None:
    response = client.post(f"{API}/login", json=GOOD)
    assert response.status_code == 204
    cookie = response.headers["set-cookie"]
    assert cookie.startswith(f"{SESSION_COOKIE}=")
    assert "HttpOnly" in cookie
    assert "SameSite=strict" in cookie
    assert "Path=/api/v1" in cookie
    assert "Max-Age=1800" in cookie


def test_cookie_is_secure_by_default(admin_settings: dict[str, object]) -> None:
    settings = Settings(_env_file=None, **{**admin_settings, "cookie_secure": True})  # type: ignore[arg-type]
    with TestClient(create_app(settings), base_url="https://testserver") as client:
        cookie = client.post(f"{API}/login", json=GOOD).headers["set-cookie"]
    assert "Secure" in cookie


def test_me_requires_a_session(client: TestClient) -> None:
    response = client.get(f"{API}/me")
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "authentication_required"


def test_me_after_login(admin_client: TestClient) -> None:
    assert admin_client.get(f"{API}/me").json() == {"username": ADMIN_USERNAME, "role": "admin"}


def test_logout_ends_the_session(admin_client: TestClient) -> None:
    assert admin_client.post(f"{API}/logout").status_code == 204
    assert admin_client.get(f"{API}/me").status_code == 401


def test_forged_cookie_is_rejected(client: TestClient) -> None:
    client.cookies.set(SESSION_COOKIE, "not.a.jwt", path="/api/v1")
    assert client.get(f"{API}/me").status_code == 401


def test_wrong_credentials_say_nothing_specific(client: TestClient) -> None:
    for body in ({**GOOD, "password": "nope"}, {**GOOD, "username": "nobody"}):
        response = client.post(f"{API}/login", json=body)
        assert response.status_code == 401
        assert response.json()["error"] == {
            "code": "invalid_credentials",
            "message": "Wrong username or password.",
        }
        assert "set-cookie" not in response.headers


def test_oversized_credentials_are_rejected_before_hashing(client: TestClient) -> None:
    response = client.post(f"{API}/login", json={**GOOD, "password": "x" * 10_000})
    assert response.status_code == 422


def test_login_is_throttled(admin_settings: dict[str, object]) -> None:
    settings = Settings(
        _env_file=None, rate_limit_login="2/minute", **admin_settings  # type: ignore[arg-type]
    )
    with TestClient(create_app(settings)) as client:
        codes = [
            client.post(f"{API}/login", json={**GOOD, "password": "guess"}).status_code
            for _ in range(3)
        ]
        # Even the right password is refused once the limit is hit.
        blocked = client.post(f"{API}/login", json=GOOD)
    assert codes == [401, 401, 429]
    assert blocked.status_code == 429
    assert blocked.json()["error"]["code"] == "rate_limited"


def test_admin_disabled_when_not_configured() -> None:
    with TestClient(create_app(Settings(_env_file=None))) as client:
        login = client.post(f"{API}/login", json=GOOD)
        me = client.get(f"{API}/me")
    assert login.status_code == 503
    assert login.json()["error"]["code"] == "admin_disabled"
    assert me.status_code == 503
