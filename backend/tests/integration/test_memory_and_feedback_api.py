"""Conversation memory and answer feedback over HTTP, with the real models and database."""

import uuid

import pytest
from fastapi.testclient import TestClient

CHAT = "/api/v1/chat"
FEEDBACK = "/api/v1/feedback"


def ask(client: TestClient, message: str, session_id: str | None = None) -> dict[str, object]:
    body: dict[str, object] = {"message": message}
    if session_id:
        body["session_id"] = session_id
    response = client.post(CHAT, json=body)
    assert response.status_code == 200, response.text
    result: dict[str, object] = response.json()
    return result


def top_id(body: dict[str, object]) -> int | None:
    sources = body["sources"]
    assert isinstance(sources, list)
    return int(sources[0]["id"]) if sources else None


# ------------------------------------------------------------------ memory


def test_follow_up_is_understood_within_a_session(client: TestClient) -> None:
    session = uuid.uuid4().hex
    ask(client, "I want to buy a gift card", session)
    follow_up = ask(client, "how long is it valid?", session)
    assert top_id(follow_up) == 48  # "Can I buy a gift card?" (valid for 2 years)


def test_without_a_session_the_same_follow_up_is_not_understood(client: TestClient) -> None:
    ask(client, "I want to buy a gift card")
    assert top_id(ask(client, "how long is it valid?")) != 48


def test_sessions_do_not_leak_into_each_other(client: TestClient) -> None:
    ask(client, "I want to buy a gift card", "session-aaaaaaaa")
    assert top_id(ask(client, "how long is it valid?", "session-bbbbbbbb")) != 48


def test_topic_switch_is_not_dragged_back(client: TestClient) -> None:
    session = uuid.uuid4().hex
    ask(client, "do you ship to Germany?", session)
    assert top_id(ask(client, "I forgot my password", session)) == 36


# ------------------------------------------------------------------ feedback


def test_each_reply_has_its_own_message_id(client: TestClient) -> None:
    first = ask(client, "How can I track my order?")
    second = ask(client, "How can I track my order?")  # served from cache
    assert uuid.UUID(str(first["message_id"]))
    assert first["message_id"] != second["message_id"]


def test_rating_a_reply_and_reading_the_summary(admin_client: TestClient) -> None:
    good = ask(admin_client, "How can I track my order?")
    bad = ask(admin_client, "the vase came broken")

    assert (
        admin_client.post(
            FEEDBACK, json={"message_id": good["message_id"], "helpful": True}
        ).status_code
        == 204
    )
    assert (
        admin_client.post(
            FEEDBACK, json={"message_id": bad["message_id"], "helpful": True}
        ).status_code
        == 204
    )
    # Changing your mind replaces the vote instead of adding one.
    assert (
        admin_client.post(
            FEEDBACK, json={"message_id": bad["message_id"], "helpful": False}
        ).status_code
        == 204
    )

    summary = admin_client.get(f"{FEEDBACK}/summary").json()
    assert (summary["total"], summary["helpful"], summary["helpful_rate"]) == (2, 1, 0.5)
    (worst,) = summary["most_unhelpful"]
    assert worst == {
        "faq_id": top_id(bad),
        "question": "My item arrived damaged. What should I do?",
        "helpful": 0,
        "unhelpful": 1,
    }


def test_unknown_reply_cannot_be_rated(client: TestClient) -> None:
    response = client.post(FEEDBACK, json={"message_id": str(uuid.uuid4()), "helpful": True})
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "reply_not_found"


@pytest.mark.parametrize(
    "payload",
    [
        {"message_id": "not-a-uuid", "helpful": True},
        {"message_id": str(uuid.uuid4())},
        {"message_id": str(uuid.uuid4()), "helpful": "yes please"},
        {"message_id": str(uuid.uuid4()), "helpful": True, "comment": "extra"},
    ],
)
def test_invalid_feedback_is_rejected(client: TestClient, payload: dict[str, object]) -> None:
    assert client.post(FEEDBACK, json=payload).status_code == 422


def test_summary_is_admin_only(client: TestClient) -> None:
    assert client.get(f"{FEEDBACK}/summary").status_code == 401


def test_feedback_unavailable_while_starting(app: object) -> None:
    response = TestClient(app).post(  # type: ignore[arg-type]
        FEEDBACK, json={"message_id": str(uuid.uuid4()), "helpful": True}
    )
    assert response.status_code == 503
