from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.core.exceptions import NotFoundError
from app.main import create_app


def _app_with_probe_routes(settings: Settings) -> FastAPI:
    app = create_app(settings)

    @app.get("/probe/boom")
    async def boom() -> None:
        msg = "secret internal detail"
        raise RuntimeError(msg)

    @app.get("/probe/missing")
    async def missing() -> None:
        raise NotFoundError

    @app.get("/probe/echo")
    async def echo(count: int) -> dict[str, int]:
        return {"count": count}

    return app


def test_unhandled_error_hides_internals(settings: Settings) -> None:
    app = _app_with_probe_routes(settings)
    with TestClient(app, raise_server_exceptions=False) as client:
        response = client.get("/probe/boom")
    assert response.status_code == 500
    assert response.json()["error"]["code"] == "internal_error"
    assert "secret" not in response.text


def test_domain_error_uses_error_shape(settings: Settings) -> None:
    with TestClient(_app_with_probe_routes(settings)) as client:
        response = client.get("/probe/missing")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


def test_validation_error_names_the_field(settings: Settings) -> None:
    with TestClient(_app_with_probe_routes(settings)) as client:
        response = client.get("/probe/echo", params={"count": "not-a-number"})
    assert response.status_code == 422
    body = response.json()["error"]
    assert body["code"] == "validation_error"
    assert "count" in body["message"]


def test_rate_limit_returns_429() -> None:
    settings = Settings(_env_file=None, environment="test", rate_limit_default="2/minute")
    with TestClient(_app_with_probe_routes(settings)) as client:
        statuses = [client.get("/probe/echo", params={"count": 1}).status_code for _ in range(3)]
    assert statuses == [200, 200, 429]


def test_health_is_never_rate_limited() -> None:
    settings = Settings(_env_file=None, environment="test", rate_limit_default="1/minute")
    with TestClient(create_app(settings)) as client:
        statuses = {client.get("/api/v1/health").status_code for _ in range(5)}
    assert statuses == {200}
