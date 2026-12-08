"""OpenAI-style chat completions (OpenAI, Groq): streamed as server-sent events."""

import json
from collections.abc import AsyncIterator, Sequence
from typing import Any, Final

import httpx2

from app.generation.llm_clients.base import LlmChunk, LlmError
from app.generation.prompts import ChatTurn

_DATA_PREFIX: Final = "data:"
_DONE: Final = "[DONE]"
HTTP_ERROR_FROM: Final = 400


class OpenAICompatibleClient:
    """Adapter for any `/chat/completions` endpoint that streams SSE.

    Groq and OpenAI share this wire format; subclasses only set defaults.
    """

    provider_name = "openai-compatible"
    # OpenAI reports token usage only when asked; other providers may reject the field.
    request_usage = False

    def __init__(
        self,
        *,
        base_url: str,
        api_key: str,
        model: str,
        timeout_seconds: float,
        transport: httpx2.AsyncBaseTransport | None = None,
    ) -> None:
        self._model = model
        self._http = httpx2.AsyncClient(
            base_url=base_url.rstrip("/"),
            headers={"Authorization": f"Bearer {api_key}"},
            timeout=timeout_seconds,
            transport=transport,
        )

    @property
    def name(self) -> str:
        """Provider name for logs."""
        return self.provider_name

    async def stream_chat(
        self, messages: Sequence[ChatTurn], *, max_tokens: int, temperature: float
    ) -> AsyncIterator[LlmChunk]:
        """POST the conversation and yield content deltas from the event stream."""
        payload: dict[str, Any] = {
            "model": self._model,
            "messages": [{"role": m.role, "content": m.content} for m in messages],
            "max_tokens": max_tokens,
            "temperature": temperature,
            "stream": True,
        }
        if self.request_usage:
            payload["stream_options"] = {"include_usage": True}
        try:
            async with self._http.stream("POST", "/chat/completions", json=payload) as response:
                if response.status_code >= HTTP_ERROR_FROM:
                    msg = f"{self.name} answered HTTP {response.status_code}"
                    raise LlmError(msg)
                async for line in response.aiter_lines():
                    chunk = _parse_sse_line(line)
                    if chunk is None:
                        continue
                    if chunk is _END:
                        return
                    yield chunk
        except httpx2.HTTPError as exc:
            msg = f"{self.name} request failed: {type(exc).__name__}"
            raise LlmError(msg) from exc

    async def aclose(self) -> None:
        """Release HTTP connections."""
        await self._http.aclose()


class OpenAIClient(OpenAICompatibleClient):
    """OpenAI's hosted models."""

    provider_name = "openai"
    request_usage = True
    default_base_url = "https://api.openai.com/v1"


class GroqClient(OpenAICompatibleClient):
    """Groq's hosted open models (usage arrives in the ``x_groq`` field)."""

    provider_name = "groq"
    default_base_url = "https://api.groq.com/openai/v1"


_END: Final = LlmChunk()


def _parse_sse_line(line: str) -> LlmChunk | None:
    """One SSE line -> a chunk, ``_END`` for [DONE], or None for anything to skip."""
    if not line.startswith(_DATA_PREFIX):
        return None  # comments, blank keep-alives, other fields
    data = line[len(_DATA_PREFIX) :].strip()
    if data == _DONE:
        return _END
    try:
        event = json.loads(data)
    except json.JSONDecodeError as exc:
        msg = "provider sent malformed stream data"
        raise LlmError(msg) from exc
    if not isinstance(event, dict) or "error" in event:
        msg = "provider reported an error in the stream"
        raise LlmError(msg)

    usage = event.get("usage") or event.get("x_groq", {}).get("usage")
    choices = event.get("choices") or []
    text = ""
    if choices:
        text = (choices[0].get("delta") or {}).get("content") or ""
    if not text and not usage:
        return None
    return LlmChunk(
        text=text,
        prompt_tokens=usage.get("prompt_tokens") if usage else None,
        completion_tokens=usage.get("completion_tokens") if usage else None,
    )
