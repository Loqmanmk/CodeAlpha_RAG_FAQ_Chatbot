"""Application settings, loaded once from the environment (12-factor)."""

import json
from functools import lru_cache
from pathlib import Path
from typing import Annotated, Literal, Self

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

Environment = Literal["development", "test", "production"]
LogLevel = Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]
RetrieverKind = Literal["tfidf", "embedding", "hybrid"]
EmbeddingDocument = Literal["question", "question_and_tags", "question_and_answer"]
# Allow-list: any other model would need re-tuning of thresholds and a new eval run.
EmbeddingModel = Literal[
    "sentence-transformers/all-MiniLM-L6-v2",
    "sentence-transformers/all-MiniLM-L12-v2",
    "sentence-transformers/all-mpnet-base-v2",
]

WILDCARD_ORIGIN = "*"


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

    @property
    def is_production(self) -> bool:
        """True when running with production hardening."""
        return self.environment == "production"


@lru_cache
def get_settings() -> Settings:
    """Return the process-wide settings instance (cached for cheap reuse)."""
    return Settings()
