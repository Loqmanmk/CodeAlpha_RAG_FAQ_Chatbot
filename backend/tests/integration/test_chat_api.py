"""POST /api/v1/chat end to end, with the real dataset, spaCy and TF-IDF."""

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.v1.schemas import MESSAGE_MAX_CHARS

URL = "/api/v1/chat"


def ask(client: TestClient, message: str) -> dict[str, object]:
    response = client.post(URL, json={"message": message})
    assert response.status_code == 200, response.text
    body: dict[str, object] = response.json()
    return body


def top_id(body: dict[str, object]) -> int:
    sources = body["sources"]
    assert isinstance(sources, list)
    first = sources[0]
    assert isinstance(first, dict)
    faq_id = first["id"]
    assert isinstance(faq_id, int)
    return faq_id


@pytest.mark.parametrize(
    ("message", "expected_id"),
    [
        ("How can I track my order?", 2),
        ("how long does shipping take", 10),
        ("I forgot my password", 36),
        ("is there a discount for students", 52),
    ],
)
def test_returns_the_matching_faq(client: TestClient, message: str, expected_id: int) -> None:
    assert top_id(ask(client, message)) == expected_id


def test_response_shape(client: TestClient) -> None:
    body = ask(client, "How can I track my order?")
    assert set(body) == {"answer", "confidence", "sources", "suggestions", "is_fallback", "mode"}
    assert isinstance(body["answer"], str)
    assert str(body["answer"]).startswith("Go to My Account > Orders")
    assert body["is_fallback"] is False
    assert body["mode"] == "extractive"
    sources = body["sources"]
    assert isinstance(sources, list)
    assert 1 <= len(sources) <= 3
    assert set(sources[0]) == {"id", "question", "category", "score", "retriever"}
    assert sources[0]["retriever"] == "tfidf"
    assert body["confidence"] == sources[0]["score"]


def test_unknown_topic_falls_back(client: TestClient) -> None:
    body = ask(client, "asdfgh qwerty")
    assert body["is_fallback"] is True
    assert body["sources"] == []
    assert body["confidence"] == 0.0


def test_message_is_trimmed(client: TestClient) -> None:
    assert top_id(ask(client, "   I forgot my password   ")) == 36


def test_session_id_is_accepted(client: TestClient) -> None:
    response = client.post(URL, json={"message": "refund", "session_id": "abc12345-session"})
    assert response.status_code == 200


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"message": ""},
        {"message": "    "},
        {"message": "x" * (MESSAGE_MAX_CHARS + 1)},
        {"message": 42},
        {"message": "hi", "unexpected": True},
        {"message": "hi", "session_id": "bad id!"},
    ],
)
def test_invalid_payloads_are_rejected(client: TestClient, payload: dict[str, object]) -> None:
    response = client.post(URL, json=payload)
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"


def test_returns_503_before_startup(app: FastAPI) -> None:
    # No lifespan: the service is not built yet, like during a cold start.
    response = TestClient(app).post(URL, json={"message": "refund"})
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "service_unavailable"


def test_health_reports_index_and_mode(client: TestClient) -> None:
    body = client.get("/api/v1/health").json()
    assert body["index_size"] == 64
    assert body["mode"] == "extractive"
