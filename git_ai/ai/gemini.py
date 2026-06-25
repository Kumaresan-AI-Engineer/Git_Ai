"""Google Gemini provider built on the ``google-genai`` SDK.

The SDK is imported lazily through :func:`_load_genai` so that importing this
module is cheap and so tests can substitute a fake. Provider-specific
exceptions are translated into git-ai's typed error hierarchy.
"""

from __future__ import annotations

from typing import Any

from git_ai.ai.provider import AIProvider
from git_ai.utils.errors import (
    AIAuthenticationError,
    AIProviderError,
    AIResponseError,
    AITimeoutError,
    ConfigurationError,
)
from git_ai.utils.logging import get_logger

logger = get_logger("ai.gemini")


def _load_genai() -> tuple[Any, Any, Any]:
    """Import and return ``(genai, types, errors)`` from the Gemini SDK.

    Raises:
        ConfigurationError: If ``google-genai`` is not installed.
    """
    try:
        from google import genai
        from google.genai import errors as genai_errors
        from google.genai import types as genai_types
    except ImportError as exc:  # pragma: no cover - environment dependent
        raise ConfigurationError(
            "The 'google-genai' package is required for the Gemini provider.",
            hint="Install it with `pip install google-genai`.",
        ) from exc
    return genai, genai_types, genai_errors


class GeminiProvider(AIProvider):
    """Generates commit messages using a Gemini model."""

    name = "gemini"

    def __init__(
        self,
        *,
        api_key: str,
        model: str = "gemini-2.5-flash",
        temperature: float = 0.4,
        max_output_tokens: int = 1024,
        timeout_seconds: float = 30.0,
        client: Any | None = None,
    ) -> None:
        self._api_key = api_key
        self._model = model
        self._temperature = temperature
        self._max_output_tokens = max_output_tokens
        self._timeout_seconds = timeout_seconds
        self._client = client  # injectable for testing

    def _client_or_create(self) -> Any:
        if self._client is None:
            genai, types, _ = _load_genai()
            self._client = genai.Client(
                api_key=self._api_key,
                http_options=types.HttpOptions(timeout=int(self._timeout_seconds * 1000)),
            )
        return self._client

    def generate(self, system_prompt: str, user_prompt: str) -> str:
        _, types, errors = _load_genai()
        client = self._client_or_create()
        config = types.GenerateContentConfig(
            system_instruction=system_prompt,
            temperature=self._temperature,
            max_output_tokens=self._max_output_tokens,
        )

        try:
            response = client.models.generate_content(
                model=self._model,
                contents=user_prompt,
                config=config,
            )
        except errors.ClientError as exc:
            raise self._map_client_error(exc) from exc
        except errors.ServerError as exc:
            raise AIProviderError(
                "Gemini returned a server error.", hint="Please retry in a moment."
            ) from exc
        except errors.APIError as exc:
            raise AIProviderError(f"Gemini API error: {exc}") from exc
        except Exception as exc:  # noqa: BLE001 - normalise SDK/transport errors
            if "timeout" in type(exc).__name__.lower() or "timeout" in str(exc).lower():
                raise AITimeoutError("The request to Gemini timed out.") from exc
            raise AIProviderError(f"Unexpected error contacting Gemini: {exc}") from exc

        text = (getattr(response, "text", None) or "").strip()
        if not text:
            raise AIResponseError("Gemini returned an empty response.")
        logger.debug("Gemini returned %d characters", len(text))
        return text

    @staticmethod
    def _map_client_error(exc: Exception) -> AIProviderError:
        """Translate a Gemini ``ClientError`` into a typed git-ai error."""
        code = getattr(exc, "code", None) or getattr(exc, "status_code", None)
        if code in (401, 403):
            return AIAuthenticationError("Gemini rejected the API key.")
        if code == 429:
            return AIProviderError(
                "Gemini rate limit exceeded.",
                hint="Wait a moment and retry, or check your quota.",
            )
        message = getattr(exc, "message", None) or str(exc)
        return AIProviderError(f"Gemini request failed: {message}")
