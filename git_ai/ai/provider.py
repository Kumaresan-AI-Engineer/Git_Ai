"""The provider abstraction and its factory.

``AIProvider`` is the seam that keeps the rest of the application independent of
any specific vendor SDK. Adding OpenAI, Claude, or Ollama means implementing
this interface and extending :func:`build_provider` — nothing else changes.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING

from git_ai.utils.errors import ConfigurationError

if TYPE_CHECKING:  # pragma: no cover - typing only
    from git_ai.config.settings import Settings

#: Providers that are planned but not yet implemented.
_PLANNED_PROVIDERS = {"openai", "claude", "anthropic", "ollama"}


class AIProvider(ABC):
    """Abstract base class for text-generating AI providers."""

    #: A short identifier for logging and diagnostics.
    name: str = "base"

    @abstractmethod
    def generate(self, system_prompt: str, user_prompt: str) -> str:
        """Return the model's text completion for the given prompts.

        Args:
            system_prompt: Instructions describing the task and constraints.
            user_prompt: The concrete request, including the staged diff.

        Returns:
            The raw generated text.

        Raises:
            AIProviderError: On any provider-side failure.
        """
        raise NotImplementedError


def build_provider(settings: Settings) -> AIProvider:
    """Construct the configured :class:`AIProvider`.

    Args:
        settings: Loaded application settings.

    Raises:
        ConfigurationError: If the provider is unknown, unimplemented, or
            required credentials are missing.
    """
    provider = (settings.provider or "gemini").strip().lower()

    if provider == "gemini":
        if not settings.gemini_api_key:
            raise ConfigurationError(
                "No Gemini API key configured.",
                hint="Set GEMINI_API_KEY in your environment or .env file.",
            )
        # Imported lazily so the heavy SDK only loads when actually needed.
        from git_ai.ai.gemini import GeminiProvider

        return GeminiProvider(
            api_key=settings.gemini_api_key,
            model=settings.model,
            temperature=settings.temperature,
            max_output_tokens=settings.max_output_tokens,
            timeout_seconds=settings.request_timeout,
        )

    if provider in _PLANNED_PROVIDERS:
        raise ConfigurationError(
            f"Provider '{provider}' is not implemented yet.",
            hint="Set PROVIDER=gemini. OpenAI, Claude, and Ollama are on the roadmap.",
        )

    raise ConfigurationError(
        f"Unknown provider '{provider}'.",
        hint="Supported provider: gemini.",
    )
