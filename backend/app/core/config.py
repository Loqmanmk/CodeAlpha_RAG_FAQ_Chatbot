"""Application settings, loaded once from the environment (12-factor)."""

import json
from functools import lru_cache
from pathlib import Path
from typing import Annotated, Literal, Self

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

Environment = Literal["development", "test", "production"]
LogLevel = Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]
RetrieverKind = Literal["tfidf", "embedding", "hybrid"]
EmbeddingDocument = Literal["question", "question_and_tags", "question_and_answer"]
LlmProvider = Literal["none", "ollama", "groq", "openai"]
KEYED_PROVIDERS: frozenset[str] = frozenset({"groq", "openai"})
# Allow-list: any other model would need re-tuning of thresholds and a new eval run.
EmbeddingModel = Literal[
    "sentence-transformers/all-MiniLM-L6-v2",
    "sentence-transformers/all-MiniLM-L12-v2",
    "sentence-transformers/all-mpnet-base-v2",
]

WILDCARD_ORIGIN = "*"
MIN_SECRET_CHARS = 32


class Settings(BaseSettings):
    """Typed, validated configuration.

    Validation runs at import of the app, so a bad deployment fails fast at
    startup instead of misbehaving on the first request.
    """

    model_config = SettingsConfigDict(
        env_prefix="APP_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        frozen=True,
    )

    app_name: str = "Smart FAQ Assistant"
    version: str = "0.1.0"
    environment: Environment = "development"
    log_level: LogLevel = "INFO"
    api_prefix: str = "/api/v1"

    cors_origins: Annotated[list[str], NoDecode] = Field(
        default_factory=lambda: ["http://localhost:5174"],
    )

    rate_limit_default: str = Field(default="60/minute", min_length=3, max_length=64)
    rate_limit_storage_uri: str = "memory://"

    # ---- Knowledge base & NLP
    faq_seed_path: Path = Path("data/faqs.json")
    spacy_model: str = Field(
        default="en_core_web_sm", pattern=r"^[a-z]{2}_core_(web|news)_(sm|md|lg)$"
    )
    nlp_max_input_chars: int = Field(default=1000, ge=50, le=10_000)

    # ---- Retrieval
    retriever: RetrieverKind = "hybrid"
    retrieval_top_k: int = Field(default=3, ge=1, le=10)
    tfidf_ngram_max: int = Field(default=2, ge=1, le=3)
    embedding_model: EmbeddingModel = "sentence-transformers/all-MiniLM-L6-v2"
    # What text represents each FAQ in embedding space. Measured with `python -m app.eval`:
    # question+tags beat question alone (Top-1 84.1% vs 77.3%) and question+answer (79.5%).
    embedding_document: EmbeddingDocument = "question_and_tags"
    # final = alpha * semantic + (1 - alpha) * lexical. 0.9 had the best MRR in the sweep.
    hybrid_alpha: float = Field(default=0.9, ge=0.0, le=1.0)
    # Candidates each child returns before fusion (larger = more exact, slower).
    hybrid_candidate_k: int = Field(default=20, ge=1, le=200)

    # ---- Answer policy
    # Below this confidence the bot does not answer and offers suggestions instead.
    # 0.45 (from the eval policy sweep): 9% wrong answers, every deferred question still
    # gets the right FAQ as a chip, and 100% of off-topic questions are declined.
    # Re-tune with `python -m app.eval` whenever the retriever settings change.
    confidence_threshold: float = Field(default=0.45, ge=0.0, le=1.0)
    suggestion_count: int = Field(default=3, ge=0, le=5)
    # Suggestions weaker than this are noise ("do you sell pizza?") and are hidden.
    suggestion_min_score: float = Field(default=0.2, ge=0.0, le=1.0)

    # ---- Cache
    cache_url: str = Field(default="memory://", pattern=r"^(memory://|rediss?://.+)$")
    cache_ttl_seconds: int = Field(default=300, ge=0, le=86_400)
    cache_max_entries: int = Field(default=1000, ge=1, le=100_000)

    # ---- Optional RAG layer (off by default: the app needs no paid key)
    llm_provider: LlmProvider = "none"
    # No default on purpose: model names change; pick one from your provider's list.
    llm_model: str | None = Field(default=None, min_length=1, max_length=128)
    llm_api_key: SecretStr | None = None  # required for groq and openai
    llm_base_url: str | None = Field(default=None, pattern=r"^https?://.+")
    llm_timeout_seconds: float = Field(default=20.0, gt=0, le=120)
    llm_max_tokens: int = Field(default=300, ge=32, le=2000)
    llm_temperature: float = Field(default=0.1, ge=0.0, le=1.0)

    # ---- Conversation memory (per session, in the cache: no state in the API process)
    memory_turns: int = Field(default=3, ge=0, le=10)  # 0 disables memory
    memory_ttl_seconds: int = Field(default=1800, ge=60, le=86_400)
    # A follow-up uses the previous question only if that makes the best match at least
    # this much more confident (from the eval: follow-ups 75% -> 83%, topic switches kept).
    memory_context_margin: float = Field(default=0.1, ge=0.0, le=1.0)

    # ---- Answer feedback: how long after a reply it can still be rated
    feedback_window_seconds: int = Field(default=86_400, ge=60, le=604_800)

    # ---- Database (FAQs). The JSON seed fills it on first start only.
    database_url: str = Field(default="sqlite:////data/faqs.db", pattern=r"^sqlite:///.+")

    # ---- Admin authentication
    # All three must be set to enable the admin panel (required in production).
    admin_username: str | None = Field(default=None, min_length=3, max_length=64)
    admin_password_hash: SecretStr | None = None  # argon2 hash: `make hash-password`
    jwt_secret: SecretStr | None = None  # >= 32 random characters
    jwt_ttl_minutes: int = Field(default=30, ge=5, le=480)
    # Secure cookies are sent over HTTPS only (browsers also allow them on localhost).
    cookie_secure: bool = True
    rate_limit_login: str = Field(default="5/minute", min_length=3, max_length=64)

    @field_validator("cors_origins", mode="before")
    @classmethod
    def _parse_origins(cls, value: object) -> object:
        """Accept origins as a JSON list or a comma-separated string."""
        if not isinstance(value, str):
            return value
        text = value.strip()
        if text.startswith("["):
            return json.loads(text)
        return [part.strip() for part in text.split(",") if part.strip()]

    @model_validator(mode="after")
    def _forbid_wildcard_in_production(self) -> Self:
        """A wildcard origin with credentials is a CSRF risk; refuse it in prod."""
        if self.is_production and WILDCARD_ORIGIN in self.cors_origins:
            msg = "APP_CORS_ORIGINS must list explicit origins in production, not '*'."
            raise ValueError(msg)
        return self

    @model_validator(mode="after")
    def _check_llm_settings(self) -> Self:
        """An enabled LLM must be fully configured: fail at startup, not on a user's question."""
        if self.llm_provider == "none":
            return self
        if self.llm_model is None:
            msg = f"APP_LLM_MODEL is required when APP_LLM_PROVIDER={self.llm_provider}."
            raise ValueError(msg)
        if self.llm_provider in KEYED_PROVIDERS and self.llm_api_key is None:
            msg = f"APP_LLM_API_KEY is required for APP_LLM_PROVIDER={self.llm_provider}."
            raise ValueError(msg)
        return self

    @model_validator(mode="after")
    def _check_admin_settings(self) -> Self:
        """Admin auth is all-or-nothing, and mandatory in production."""
        values = (self.admin_username, self.admin_password_hash, self.jwt_secret)
        configured = sum(value is not None for value in values)
        if configured not in (0, len(values)):
            msg = "Set APP_ADMIN_USERNAME, APP_ADMIN_PASSWORD_HASH and APP_JWT_SECRET together."
            raise ValueError(msg)
        if self.is_production and configured == 0:
            msg = "Admin credentials and APP_JWT_SECRET are required in production."
            raise ValueError(msg)
        if (
            self.jwt_secret is not None
            and len(self.jwt_secret.get_secret_value()) < MIN_SECRET_CHARS
        ):
            msg = f"APP_JWT_SECRET must be at least {MIN_SECRET_CHARS} characters."
            raise ValueError(msg)
        if self.admin_password_hash is not None and not (
            self.admin_password_hash.get_secret_value().startswith("$argon2")
        ):
            msg = "APP_ADMIN_PASSWORD_HASH must be an argon2 hash (see `make hash-password`)."
            raise ValueError(msg)
        return self

    @property
    def is_production(self) -> bool:
        """True when running with production hardening."""
        return self.environment == "production"

    @property
    def admin_enabled(self) -> bool:
        """True when the admin panel can be used."""
        return self.admin_username is not None


@lru_cache
def get_settings() -> Settings:
    """Return the process-wide settings instance (cached for cheap reuse)."""
    return Settings()
