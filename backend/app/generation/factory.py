"""Build the answer generator and, when configured, the LLM client (Factory)."""

from typing import assert_never

from app.core.config import Settings
from app.domain.interfaces import AnswerGenerator
from app.generation.extractive import ExtractiveAnswerGenerator
from app.generation.llm_clients.base import LlmClient
from app.generation.llm_clients.ollama import OllamaClient
from app.generation.llm_clients.openai_compatible import GroqClient, OpenAIClient
from app.generation.llm_rag import LlmAnswerGenerator


def build_llm_client(settings: Settings) -> LlmClient | None:
    """The configured provider adapter, or None in extractive-only mode.

    Settings validation already guarantees a model (and a key where needed).
    """
    model = settings.llm_model or ""
    key = settings.llm_api_key.get_secret_value() if settings.llm_api_key else ""
    timeout = settings.llm_timeout_seconds
    match settings.llm_provider:
        case "none":
            return None
        case "ollama":
            url = settings.llm_base_url or OllamaClient.default_base_url
            return OllamaClient(base_url=url, model=model, timeout_seconds=timeout)
        case "groq":
            url = settings.llm_base_url or GroqClient.default_base_url
            return GroqClient(base_url=url, api_key=key, model=model, timeout_seconds=timeout)
        case "openai":
            url = settings.llm_base_url or OpenAIClient.default_base_url
            return OpenAIClient(base_url=url, api_key=key, model=model, timeout_seconds=timeout)
        case _:  # pragma: no cover - Settings only allows the providers above
            assert_never(settings.llm_provider)


def build_generator(settings: Settings, client: LlmClient | None) -> AnswerGenerator:
    """RAG when an LLM is configured, extractive otherwise (always the safe fallback)."""
    if client is None:
        return ExtractiveAnswerGenerator()
    return LlmAnswerGenerator(
        client, max_tokens=settings.llm_max_tokens, temperature=settings.llm_temperature
    )
