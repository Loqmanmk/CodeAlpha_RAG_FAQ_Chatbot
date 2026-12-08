"""POST /api/v1/chat/stream: server-sent events, extractive and RAG."""

import json

import pytest
from fastapi.testclient import TestClient

from app import container
from app.core.config import Settings
from app.generation.llm_clients.base import LlmChunk
from app.main import create_app
from app.services import chat_service as chat_service_module
from tests.fakes import FakeLlmClient

URL = "/api/v1/chat/stream"


def parse_sse(body: str) -> list[tuple[str, dict[str, object]]]:
    events = []
    for block in body.strip().split("\n\n"):
        fields = dict(line.split(": ", 1) for line in block.splitlines())
        events.append((fields["event"], json.loads(fields["data"])))
    return events


def stream(client: TestClient, message: str) -> list[tuple[str, dict[str, object]]]:
    response = client.post(URL, json={"message": message})
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/event-stream")
    assert response.headers["cache-control"] == "no-cache"
    return parse_sse(response.text)


def test_extractive_stream_is_a_single_done_event(client: TestClient) -> None:
    events = stream(client, "How can I track my order?")
    assert [name for name, _ in events] == ["done"]
    done = events[0][1]
    assert done["mode"] == "extractive"
    assert str(done["answer"]).startswith("Go to My Account > Orders")
    # Same contract as POST /chat.
    same = client.post("/api/v1/chat", json={"message": "How can I track my order?"}).json()
    assert {**done, "message_id": ""} == {**same, "message_id": ""}


def test_stream_validates_input_like_chat(client: TestClient) -> None:
    response = client.post(URL, json={"message": "   "})
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"


def test_unexpected_failure_is_reported_in_band(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def explode(*_: object, **__: object) -> None:
        msg = "secret internal detail"
        raise RuntimeError(msg)

    monkeypatch.setattr(chat_service_module.asyncio, "to_thread", explode)
    response = client.post(URL, json={"message": "hello"})
    events = parse_sse(response.text)
    assert events == [
        (
            "error",
            {
                "error": {
                    "code": "internal_error",
                    "message": "Something went wrong on our side. Please try again.",
                }
            },
        )
    ]
    assert "secret" not in response.text


# ------------------------------------------------------------------ RAG end to end


@pytest.fixture
def rag_client(
    settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> tuple[TestClient, FakeLlmClient]:
    llm = FakeLlmClient(
        [LlmChunk(text="Standard delivery takes "), LlmChunk(text="3 to 5 business days [1].")]
    )
    monkeypatch.setattr(container, "build_llm_client", lambda _settings: llm)
    rag_settings = settings.model_copy(update={"llm_provider": "ollama", "llm_model": "test"})
    return TestClient(create_app(rag_settings)), llm


def test_rag_streams_tokens_then_the_grounded_reply(
    rag_client: tuple[TestClient, FakeLlmClient],
) -> None:
    client, llm = rag_client
    with client:
        events = stream(client, "how long does delivery take")
        health = client.get("/api/v1/health").json()

    names = [name for name, _ in events]
    assert names == ["token", "token", "done"]
    assert "".join(str(data["text"]) for name, data in events if name == "token") == (
        "Standard delivery takes 3 to 5 business days [1]."
    )
    done = events[-1][1]
    assert done["mode"] == "rag"
    assert done["answer"] == "Standard delivery takes 3 to 5 business days."
    sources = done["sources"]
    assert isinstance(sources, list)
    assert [s["question"] for s in sources] == ["How long does delivery take?"]  # the cited FAQ
    # The model only saw the retrieved FAQs and the question, inside delimiters.
    (messages,) = llm.received
    assert "<question>\nhow long does delivery take\n</question>" in messages[1].content
    assert health["mode"] == "rag"
    assert llm.closed  # the HTTP client is released at shutdown


def test_rag_outage_still_answers(settings: Settings, monkeypatch: pytest.MonkeyPatch) -> None:
    llm = FakeLlmClient(fail_after=0)
    monkeypatch.setattr(container, "build_llm_client", lambda _settings: llm)
    rag_settings = settings.model_copy(update={"llm_provider": "ollama", "llm_model": "test"})
    with TestClient(create_app(rag_settings)) as client:
        events = stream(client, "How can I track my order?")
    assert [name for name, _ in events] == ["done"]
    assert events[0][1]["mode"] == "extractive"
    assert str(events[0][1]["answer"]).startswith("Go to My Account > Orders")
