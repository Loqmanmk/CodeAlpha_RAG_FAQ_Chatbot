"""FAQ CRUD over HTTP, including the key promise: edits re-index the assistant."""

import pytest
from fastapi.testclient import TestClient

from app.api.deps import SESSION_COOKIE

FAQS = "/api/v1/faqs"
CHAT = "/api/v1/chat"

NEW_FAQ = {
    "question": "Do you offer gift wrapping?",
    "answer": "Yes. Choose Gift wrap at checkout for 3 dollars per item.",
    "category": "products",
    "tags": ["gift-wrap", "present", "Gift-Wrap"],
}


def ask(client: TestClient, message: str) -> dict[str, object]:
    body: dict[str, object] = client.post(CHAT, json={"message": message}).json()
    return body


def top_question(body: dict[str, object]) -> str | None:
    sources = body["sources"]
    assert isinstance(sources, list)
    return str(sources[0]["question"]) if sources else None


# ------------------------------------------------------------------ public reads


def test_list_is_public_and_seeded(client: TestClient) -> None:
    faqs = client.get(FAQS).json()
    assert len(faqs) == 64
    assert set(faqs[0]) == {"id", "question", "answer", "category", "tags"}


def test_filter_by_text_and_category(client: TestClient) -> None:
    assert [f["id"] for f in client.get(FAQS, params={"q": "paypal"}).json()] == [27]
    by_category = client.get(FAQS, params={"category": "privacy"}).json()
    assert {f["category"] for f in by_category} == {"privacy"}
    assert len(by_category) == 5


def test_invalid_filters_are_rejected(client: TestClient) -> None:
    assert client.get(FAQS, params={"category": "weather"}).status_code == 422
    assert client.get(FAQS, params={"q": "x" * 101}).status_code == 422


def test_trailing_slash_is_not_redirected(client: TestClient) -> None:
    # A redirect would expose the internal host name behind the proxy.
    response = client.get(f"{FAQS}/", follow_redirects=False)
    assert response.status_code == 404
    assert "location" not in response.headers


def test_unavailable_while_starting(app: object) -> None:
    # No lifespan yet: the database and index are not ready.
    response = TestClient(app).get(FAQS)  # type: ignore[arg-type]
    assert response.status_code == 503


def test_get_one_and_missing(client: TestClient) -> None:
    assert client.get(f"{FAQS}/36").json()["question"].startswith("I forgot my password")
    assert client.get(f"{FAQS}/9999").status_code == 404
    assert client.get(f"{FAQS}/0").status_code == 422


# ------------------------------------------------------------------ writes need admin


@pytest.mark.parametrize(
    ("method", "path"),
    [("post", FAQS), ("put", f"{FAQS}/1"), ("delete", f"{FAQS}/1")],
)
def test_writes_require_admin(client: TestClient, method: str, path: str) -> None:
    response = client.request(method.upper(), path, json=NEW_FAQ)
    assert response.status_code == 401
    assert client.get(f"{FAQS}/1").status_code == 200  # nothing changed


def test_expired_or_forged_session_cannot_write(client: TestClient) -> None:
    client.cookies.set(SESSION_COOKIE, "forged", path="/api/v1")
    assert client.post(FAQS, json=NEW_FAQ).status_code == 401


# ------------------------------------------------------------------ CRUD + re-index


def test_created_faq_is_answered_immediately(admin_client: TestClient) -> None:
    before = ask(admin_client, "can you gift wrap my order?")
    assert top_question(before) != NEW_FAQ["question"]

    response = admin_client.post(FAQS, json=NEW_FAQ)
    assert response.status_code == 201
    created = response.json()
    assert created["id"] == 65
    assert created["tags"] == ["gift-wrap", "present"]  # normalized and de-duplicated

    after = ask(admin_client, "can you gift wrap my order?")
    assert top_question(after) == NEW_FAQ["question"]
    assert after["answer"] == NEW_FAQ["answer"]
    assert admin_client.get("/api/v1/health").json()["index_size"] == 65


def test_updated_answer_is_used_immediately_even_if_cached(admin_client: TestClient) -> None:
    question = "I forgot my password"
    first = ask(admin_client, question)  # also fills the answer cache
    faq = admin_client.get(f"{FAQS}/36").json()

    edited = {**faq, "answer": "Use the Forgot password link; the reset link lasts 15 minutes."}
    del edited["id"]
    assert admin_client.put(f"{FAQS}/36", json=edited).status_code == 200

    second = ask(admin_client, question)
    assert second["answer"] == edited["answer"]
    assert second["answer"] != first["answer"]


def test_deleted_faq_is_no_longer_answered(admin_client: TestClient) -> None:
    assert top_question(ask(admin_client, "Do you have physical stores?")) == (
        "Do you have physical stores?"
    )
    assert admin_client.delete(f"{FAQS}/63").status_code == 204
    after = ask(admin_client, "Do you have physical stores?")
    assert top_question(after) != "Do you have physical stores?"
    assert "Do you have physical stores?" not in after["suggestions"]  # type: ignore[operator]
    assert admin_client.get(f"{FAQS}/63").status_code == 404


def test_duplicate_question_conflicts(admin_client: TestClient) -> None:
    duplicate = {**NEW_FAQ, "question": "  how CAN i track my order? "}
    response = admin_client.post(FAQS, json=duplicate)
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "duplicate_question"


def test_update_and_delete_missing(admin_client: TestClient) -> None:
    assert admin_client.put(f"{FAQS}/9999", json=NEW_FAQ).status_code == 404
    assert admin_client.delete(f"{FAQS}/9999").status_code == 404


@pytest.mark.parametrize(
    "invalid",
    [
        {"question": "Hi?"},
        {"answer": "   "},
        {"answer": "x" * 2001},
        {"category": "weather"},
        {"tags": ["has space"]},
        {"tags": [f"tag{i}" for i in range(11)]},
        {"unexpected": "field"},
    ],
)
def test_invalid_faq_is_rejected(admin_client: TestClient, invalid: dict[str, object]) -> None:
    response = admin_client.post(FAQS, json={**NEW_FAQ, **invalid})
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"
    assert len(admin_client.get(FAQS).json()) == 64


def test_edits_survive_a_restart(admin_client: TestClient, settings: object) -> None:
    from app.main import create_app  # noqa: PLC0415 - a second app on the same database

    admin_client.post(FAQS, json=NEW_FAQ)
    with TestClient(create_app(settings)) as restarted:  # type: ignore[arg-type]
        assert len(restarted.get(FAQS).json()) == 65
