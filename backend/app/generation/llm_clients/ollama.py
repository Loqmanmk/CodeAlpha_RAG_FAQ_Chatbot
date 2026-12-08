"""Local models through Ollama's native chat API (streamed as JSON lines)."""

import json
from collections.abc import AsyncIterator, Sequence
from typing import Any, Final

import httpx2

from app.generation.llm_clients.base import LlmChunk, LlmError
from app.generation.prompts import ChatTurn

HTTP_ERROR_FROM: Final = 400


class OllamaClient:
    """Adapter for a self-hosted Ollama server: no API key, no data leaves the machine."""

    default_base_url = "http://ollama:11434"

    def __init__(
        self,
        *,
        base_url: str,
        model: str,
        timeout_seconds: float,
        transport: httpx2.AsyncBaseTransport | None = None,
    ) -> None:
        self._model = model
        self._http = httpx2.AsyncClient(
            base_url=base_url.rstrip("/"), timeout=timeout_seconds, transport=transport
        )

    @property
    def name(self) -> str:
        """Provider name for logs."""
        return "ollama"

    async def stream_chat(
        self, messages: Sequence[ChatTurn], *, max_tokens: int, temperature: float
    ) -> AsyncIterator[LlmChunk]:
        """POST /api/chat and yield message deltas, then the token counts."""
        payload: dict[str, Any] = {
            "model": self._model,
            "messages": [{"role": m.role, "content": m.content} for m in messages],
            "stream": True,
            "options": {"temperature": temperature, "num_predict": max_tokens},
        }
        try:
            async with self._http.stream("POST", "/api/chat", json=payload) as response:
                if response.status_code >= HTTP_ERROR_FROM:
                    # 404 usually means the model was not pulled yet (`make llm-pull`).
                    msg = f"ollama answered HTTP {response.status_code}"
                    raise LlmError(msg)
                async for line in response.aiter_lines():
                    if not line.strip():
                        continue
                    chunk, done = _parse_line(line)
                    if chunk is not None:
                        yield chunk
                    if done:
                        return
        except httpx2.HTTPError as exc:
            msg = f"ollama request failed: {type(exc).__name__}"
            raise LlmError(msg) from exc

    async def aclose(self) -> None:
        """Release HTTP connections."""
        await self._http.aclose()


def _parse_line(line: str) -> tuple[LlmChunk | None, bool]:
    try:
        event = json.loads(line)
    except json.JSONDecodeError as exc:
        msg = "ollama sent malformed stream data"
        raise LlmError(msg) from exc
    if not isinstance(event, dict) or "error" in event:
        msg = "ollama reported an error in the stream"
        raise LlmError(msg)
    done = bool(event.get("done"))
    text = (event.get("message") or {}).get("content") or ""
    if done:
        return (
            LlmChunk(
                text=text,
                prompt_tokens=event.get("prompt_eval_count"),
                completion_tokens=event.get("eval_count"),
            ),
            True,
        )
    return (LlmChunk(text=text) if text else None), False
