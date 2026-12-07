"""Application settings, loaded once from the environment (12-factor)."""

import json
from functools import lru_cache
from typing import Annotated, Literal, Self

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

Environment = Literal["development", "test", "production"]
LogLevel = Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]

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
