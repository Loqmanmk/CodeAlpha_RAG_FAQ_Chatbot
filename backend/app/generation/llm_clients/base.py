"""The provider-neutral contract every LLM adapter implements."""

from collections.abc import AsyncIterator, Sequence
from dataclasses import dataclass
from typing import Protocol

from app.generation.prompts import ChatTurn


class LlmError(Exception):
    """Any provider failure (network, timeout, HTTP error, bad payload).

    Messages are safe to log: never the API key or the prompt.
    """


@dataclass(frozen=True, slots=True)
class LlmChunk:
    """A piece of streamed output, or the final token counts (when the provider sends them)."""

    text: str = ""
    prompt_tokens: int | None = None
    completion_tokens: int | None = None


class LlmClient(Protocol):
    """Streams a chat completion. Adapters hide each provider's wire format."""

    @property
    def name(self) -> str:
        """Provider name for logs (e.g. "ollama")."""
        ...

    def stream_chat(
        self, messages: Sequence[ChatTurn], *, max_tokens: int, temperature: float
    ) -> AsyncIterator[LlmChunk]:
        """Yield text deltas as they arrive; raise ``LlmError`` on failure."""
        ...

    async def aclose(self) -> None:
        """Release HTTP connections."""
        ...
