from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app

API = "/api/v1"


def test_health_reports_ok(client: TestClient) -> None:
    response = client.get(f"{API}/health")
    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "version": "0.1.0",
        "environment": "test",
        "index_size": 64,
        "mode": "extractive",
    }


def test_health_works_before_startup(app: FastAPI) -> None:
    # Liveness must answer even while models are still loading.
    body = TestClient(app).get(f"{API}/health").json()
    assert body["status"] == "ok"
    assert body["index_size"] == 0


def test_ready_after_startup(client: TestClient) -> None:
    response = client.get(f"{API}/ready")
    assert response.status_code == 200
    assert response.json() == {"status": "ready"}


def test_not_ready_before_startup(app: FastAPI) -> None:
    # Without the context manager the lifespan never runs, like a cold start.
    response = TestClient(app).get(f"{API}/ready")
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "service_unavailable"


def test_request_id_is_generated(client: TestClient) -> None:
    response = client.get(f"{API}/health")
    assert len(response.headers["X-Request-ID"]) == 32


def test_valid_request_id_is_propagated(client: TestClient) -> None:
    response = client.get(f"{API}/health", headers={"X-Request-ID": "trace-12345678"})
    assert response.headers["X-Request-ID"] == "trace-12345678"


def test_malformed_request_id_is_replaced(client: TestClient) -> None:
    response = client.get(f"{API}/health", headers={"X-Request-ID": "<script>"})
    assert response.headers["X-Request-ID"] != "<script>"


def test_security_headers_present(client: TestClient) -> None:
    headers = client.get(f"{API}/health").headers
    assert headers["X-Content-Type-Options"] == "nosniff"
    assert headers["X-Frame-Options"] == "DENY"
    assert headers["Referrer-Policy"] == "strict-origin-when-cross-origin"
    assert "default-src 'none'" in headers["Content-Security-Policy"]
    assert "Strict-Transport-Security" not in headers


def test_hsts_enabled_in_production(admin_settings: dict[str, object]) -> None:
    settings = Settings(_env_file=None, environment="production", **admin_settings)  # type: ignore[arg-type]
    with TestClient(create_app(settings)) as client:
        headers = client.get(f"{API}/health").headers
    assert "max-age" in headers["Strict-Transport-Security"]


def test_unknown_route_uses_error_shape(client: TestClient) -> None:
    response = client.get(f"{API}/does-not-exist")
    assert response.status_code == 404
    assert response.json() == {"error": {"code": "not_found", "message": "Not Found."}}


def test_cors_allows_configured_origin(client: TestClient) -> None:
    response = client.get(f"{API}/health", headers={"Origin": "http://localhost:5173"})
    assert response.headers["access-control-allow-origin"] == "http://localhost:5173"


def test_cors_ignores_unknown_origin(client: TestClient) -> None:
    response = client.get(f"{API}/health", headers={"Origin": "http://evil.test"})
    assert "access-control-allow-origin" not in response.headers


def test_openapi_is_versioned(client: TestClient) -> None:
    response = client.get(f"{API}/openapi.json")
    assert response.status_code == 200
    assert f"{API}/health" in response.json()["paths"]
