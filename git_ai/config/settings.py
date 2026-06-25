"""Typed application settings.

Values are read (in priority order) from explicit constructor arguments, then
real environment variables, then a ``.env`` file. Aliases keep the public env
names friendly (``GEMINI_API_KEY``, ``PROVIDER``) while the more specific
options use a ``GIT_AI_`` prefix to avoid clashes.
"""

from __future__ import annotations

from pathlib import Path

from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime configuration for git-ai."""

    model_config = SettingsConfigDict(
        env_file=(".env",),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
        populate_by_name=True,
        protected_namespaces=(),
    )

    provider: str = Field(
        default="gemini",
        validation_alias=AliasChoices("PROVIDER", "GIT_AI_PROVIDER"),
        description="Active AI provider. Currently only 'gemini' is implemented.",
    )
    gemini_api_key: str | None = Field(
        default=None,
        validation_alias=AliasChoices(
            "GEMINI_API_KEY", "GOOGLE_API_KEY", "GOOGLE_GENAI_API_KEY"
        ),
        description="API key for Google Gemini.",
    )
    model: str = Field(
        default="gemini-2.5-flash",
        validation_alias=AliasChoices("GIT_AI_MODEL", "GEMINI_MODEL"),
        description="Model identifier passed to the provider.",
    )
    temperature: float = Field(
        default=0.4,
        ge=0.0,
        le=2.0,
        validation_alias=AliasChoices("GIT_AI_TEMPERATURE"),
        description="Sampling temperature; lower is more deterministic.",
    )
    max_output_tokens: int = Field(
        default=1024,
        gt=0,
        validation_alias=AliasChoices("GIT_AI_MAX_OUTPUT_TOKENS"),
        description="Maximum tokens the model may return.",
    )
    request_timeout: float = Field(
        default=30.0,
        gt=0,
        validation_alias=AliasChoices("GIT_AI_REQUEST_TIMEOUT"),
        description="Per-request timeout in seconds.",
    )
    history_limit: int = Field(
        default=100,
        ge=0,
        validation_alias=AliasChoices("GIT_AI_HISTORY_LIMIT"),
        description="Number of recent commits inspected for style learning.",
    )
    max_diff_chars: int = Field(
        default=12000,
        gt=0,
        validation_alias=AliasChoices("GIT_AI_MAX_DIFF_CHARS"),
        description="Upper bound on diff characters sent to the model.",
    )
    log_level: str = Field(
        default="WARNING",
        validation_alias=AliasChoices("GIT_AI_LOG_LEVEL", "LOG_LEVEL"),
        description="Logging verbosity.",
    )


def load_settings(env_file: str | Path | None = None) -> Settings:
    """Load :class:`Settings`, optionally from a specific ``.env`` file.

    Args:
        env_file: Path to an alternative env file. When ``None`` the default
            ``.env`` discovery (relative to the working directory) is used.
    """
    if env_file is not None:
        return Settings(_env_file=str(env_file))  # type: ignore[call-arg]
    return Settings()
