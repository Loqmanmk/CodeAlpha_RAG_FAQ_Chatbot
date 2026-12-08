"""Provider adapters against a fake HTTP transport (no network, no key)."""

import json
from collections.abc import Callable

import httpx2
import pytest

from app.generation.llm_clients.base import LlmChunk, LlmError
from app.generation.llm_clients.ollama import OllamaClient
from app.generation.llm_clients.openai_compatible import GroqClient, OpenAIClient
from app.generation.prompts import ChatTurn

MESSAGES = [ChatTurn("system", "rules"), ChatTurn("user", "question")]


def transport(
    status: int, body: str, seen: list[httpx2.Request] | None = None
) -> httpx2.MockTransport:
    def handler(request: httpx2.Request) -> httpx2.Response:
        if seen is not None:
            seen.append(request)
        return httpx2.Response(status, content=body.encode())

    return httpx2.MockTransport(handler)


def failing_transport(error: Callable[[httpx2.Request], Exception]) -> httpx2.MockTransport:
    def handler(request: httpx2.Request) -> httpx2.Response:
        raise error(request)

    return httpx2.MockTransport(handler)


async def collect(client: OpenAIClient | GroqClient | OllamaClient) -> list[LlmChunk]:
    try:
        return [c async for c in client.stream_chat(MESSAGES, max_tokens=50, temperature=0.1)]
    finally:
        await client.aclose()


def sse(*events: object) -> str:
    lines = [f"data: {json.dumps(e)}" for e in events]
    return "\n\n".join([": keep-alive", *lines, "data: [DONE]"]) + "\n\n"


def delta(text: str) -> dict[str, object]:
    return {"choices": [{"delta": {"content": text}}]}


# ------------------------------------------------------------------ OpenAI / Groq


async def test_openai_streams_deltas_and_usage() -> None:
    seen: list[httpx2.Request] = []
    body = sse(
        delta("Hel"),
        delta("lo"),
        {"choices": [], "usage": {"prompt_tokens": 12, "completion_tokens": 2}},
    )
    client = OpenAIClient(
        base_url="https://llm.test/v1",
        api_key="sk-test",
        model="m1",
        timeout_seconds=5,
        transport=transport(200, body, seen),
    )

    chunks = await collect(client)

    assert [c.text for c in chunks] == ["Hel", "lo", ""]
    assert (chunks[-1].prompt_tokens, chunks[-1].completion_tokens) == (12, 2)
    request = seen[0]
    assert request.url == "https://llm.test/v1/chat/completions"
    assert request.headers["Authorization"] == "Bearer sk-test"
    payload = json.loads(request.content)
    assert payload["model"] == "m1"
    assert payload["stream"] is True
    assert payload["stream_options"] == {"include_usage": True}
    assert payload["messages"] == [
        {"role": "system", "content": "rules"},
        {"role": "user", "content": "question"},
    ]


async def test_groq_reads_usage_from_x_groq_and_skips_stream_options() -> None:
    seen: list[httpx2.Request] = []
    last = {
        "choices": [{"delta": {}}],
        "x_groq": {"usage": {"prompt_tokens": 5, "completion_tokens": 1}},
    }
    client = GroqClient(
        base_url="https://groq.test/v1",
        api_key="gsk",
        model="m",
        timeout_seconds=5,
        transport=transport(200, sse(delta("Hi"), last), seen),
    )

    chunks = await collect(client)

    assert chunks[-1].prompt_tokens == 5
    assert "stream_options" not in json.loads(seen[0].content)
    assert client.name == "groq"


@pytest.mark.parametrize(
    ("status", "body"),
    [
        (401, '{"error": "bad key"}'),
        (200, "data: {not json}\n\n"),
        (200, 'data: {"error": {"message": "overloaded"}}\n\n'),
        (200, "data: [1, 2]\n\n"),
    ],
)
async def test_openai_failures_become_llm_errors(status: int, body: str) -> None:
    client = OpenAIClient(
        base_url="https://llm.test/v1",
        api_key="sk-test",
        model="m",
        timeout_seconds=5,
        transport=transport(status, body),
    )
    with pytest.raises(LlmError) as raised:
        await collect(client)
    assert "sk-test" not in str(raised.value)


async def test_network_errors_become_llm_errors() -> None:
    client = OpenAIClient(
        base_url="https://llm.test/v1",
        api_key="k",
        model="m",
        timeout_seconds=5,
        transport=failing_transport(lambda r: httpx2.ConnectTimeout("slow", request=r)),
    )
    with pytest.raises(LlmError, match="ConnectTimeout"):
        await collect(client)


# ------------------------------------------------------------------ Ollama


def ndjson(*events: object) -> str:
    return "\n".join(json.dumps(e) for e in events) + "\n"


async def test_ollama_streams_lines_and_final_counts() -> None:
    seen: list[httpx2.Request] = []
    body = ndjson(
        {"message": {"content": "Hel"}, "done": False},
        {"message": {"content": ""}, "done": False},
        {"message": {"content": "lo"}, "done": False},
        {"message": {"content": ""}, "done": True, "prompt_eval_count": 30, "eval_count": 2},
    )
    client = OllamaClient(
        base_url="http://ollama.test",
        model="small",
        timeout_seconds=5,
        transport=transport(200, "\n" + body, seen),
    )

    chunks = await collect(client)

    assert [c.text for c in chunks] == ["Hel", "lo", ""]
    assert (chunks[-1].prompt_tokens, chunks[-1].completion_tokens) == (30, 2)
    payload = json.loads(seen[0].content)
    assert seen[0].url == "http://ollama.test/api/chat"
    assert payload["options"] == {"temperature": 0.1, "num_predict": 50}
    assert "Authorization" not in seen[0].headers


@pytest.mark.parametrize(
    ("status", "body", "match"),
    [
        (404, '{"error": "model not found"}', "HTTP 404"),
        (200, "{broken\n", "malformed"),
        (200, '{"error": "out of memory"}\n', "error"),
    ],
)
async def test_ollama_failures_become_llm_errors(status: int, body: str, match: str) -> None:
    client = OllamaClient(
        base_url="http://ollama.test",
        model="m",
        timeout_seconds=5,
        transport=transport(status, body),
    )
    with pytest.raises(LlmError, match=match):
        await collect(client)


async def test_ollama_unreachable() -> None:
    client = OllamaClient(
        base_url="http://ollama.test",
        model="m",
        timeout_seconds=5,
        transport=failing_transport(lambda r: httpx2.ConnectError("refused", request=r)),
    )
    with pytest.raises(LlmError, match="ConnectError"):
        await collect(client)


async def test_openai_stream_without_done_marker_and_role_only_events() -> None:
    body = "\n\n".join(
        f"data: {json.dumps(e)}"
        for e in ({"choices": [{"delta": {"role": "assistant"}}]}, delta("Hi"))
    )
    client = OpenAIClient(
        base_url="https://llm.test/v1",
        api_key="k",
        model="m",
        timeout_seconds=5,
        transport=transport(200, body),
    )
    assert [c.text for c in await collect(client)] == ["Hi"]


async def test_ollama_stream_without_done_line() -> None:
    client = OllamaClient(
        base_url="http://ollama.test",
        model="m",
        timeout_seconds=5,
        transport=transport(200, ndjson({"message": {"content": "Hi"}})),
    )
    assert client.name == "ollama"
    assert [c.text for c in await collect(client)] == ["Hi"]
