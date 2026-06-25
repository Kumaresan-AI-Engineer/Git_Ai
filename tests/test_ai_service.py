"""Tests for the AI provider layer (Gemini provider + factory).

The Gemini SDK is replaced wholesale via ``_load_genai`` so these tests run
without the real package and never touch the network.
"""

from __future__ import annotations

import pytest

from git_ai.ai import gemini
from git_ai.ai.gemini import GeminiProvider
from git_ai.ai.provider import build_provider
from git_ai.config.settings import Settings
from git_ai.utils.errors import (
    AIAuthenticationError,
    AIProviderError,
    AIResponseError,
    AITimeoutError,
    ConfigurationError,
)


# --- Fakes standing in for the google-genai SDK ---------------------------- #
class FakeTypes:
    class GenerateContentConfig:
        def __init__(self, **kwargs) -> None:
            self.kwargs = kwargs

    class HttpOptions:
        def __init__(self, **kwargs) -> None:
            self.kwargs = kwargs


class FakeErrors:
    class APIError(Exception):
        def __init__(self, message: str = "", code: int | None = None) -> None:
            super().__init__(message)
            self.message = message
            self.code = code

    class ClientError(APIError):
        pass

    class ServerError(APIError):
        pass


class FakeResponse:
    def __init__(self, text: str | None) -> None:
        self.text = text


class FakeModels:
    def __init__(self, response=None, exc=None) -> None:
        self._response = response
        self._exc = exc
        self.last_call: dict | None = None

    def generate_content(self, *, model, contents, config):
        self.last_call = {"model": model, "contents": contents, "config": config}
        if self._exc is not None:
            raise self._exc
        return self._response


class FakeClient:
    def __init__(self, response=None, exc=None) -> None:
        self.models = FakeModels(response=response, exc=exc)


@pytest.fixture(autouse=True)
def patch_genai(monkeypatch: pytest.MonkeyPatch) -> None:
    """Swap the SDK loader for fakes in every test in this module."""
    monkeypatch.setattr(gemini, "_load_genai", lambda: (object(), FakeTypes, FakeErrors))


def _provider(client: FakeClient) -> GeminiProvider:
    return GeminiProvider(api_key="test-key", client=client)


def test_generate_returns_text_and_passes_model() -> None:
    client = FakeClient(response=FakeResponse("feat(auth): add login"))
    provider = _provider(client)
    assert provider.generate("sys", "user") == "feat(auth): add login"
    assert client.models.last_call["model"] == "gemini-2.5-flash"
    assert client.models.last_call["contents"] == "user"


def test_generate_strips_whitespace() -> None:
    client = FakeClient(response=FakeResponse("  fix: thing  \n"))
    assert _provider(client).generate("s", "u") == "fix: thing"


def test_empty_response_raises() -> None:
    client = FakeClient(response=FakeResponse("   "))
    with pytest.raises(AIResponseError):
        _provider(client).generate("s", "u")


def test_none_response_raises() -> None:
    client = FakeClient(response=FakeResponse(None))
    with pytest.raises(AIResponseError):
        _provider(client).generate("s", "u")


def test_authentication_error_mapped() -> None:
    client = FakeClient(exc=FakeErrors.ClientError("bad key", code=401))
    with pytest.raises(AIAuthenticationError):
        _provider(client).generate("s", "u")


def test_rate_limit_mapped_to_provider_error() -> None:
    client = FakeClient(exc=FakeErrors.ClientError("slow down", code=429))
    with pytest.raises(AIProviderError):
        _provider(client).generate("s", "u")


def test_server_error_mapped() -> None:
    client = FakeClient(exc=FakeErrors.ServerError("boom", code=503))
    with pytest.raises(AIProviderError):
        _provider(client).generate("s", "u")


def test_timeout_mapped() -> None:
    class ConnectTimeout(Exception):
        pass

    client = FakeClient(exc=ConnectTimeout("deadline exceeded"))
    with pytest.raises(AITimeoutError):
        _provider(client).generate("s", "u")


# --- Factory --------------------------------------------------------------- #
def test_factory_builds_gemini() -> None:
    settings = Settings(gemini_api_key="key", provider="gemini")
    provider = build_provider(settings)
    assert isinstance(provider, GeminiProvider)


def test_factory_requires_api_key() -> None:
    settings = Settings(gemini_api_key=None, provider="gemini")
    with pytest.raises(ConfigurationError):
        build_provider(settings)


def test_factory_rejects_unknown_provider() -> None:
    settings = Settings(gemini_api_key="key", provider="totally-made-up")
    with pytest.raises(ConfigurationError):
        build_provider(settings)


def test_factory_reports_unimplemented_provider() -> None:
    settings = Settings(gemini_api_key="key", provider="openai")
    with pytest.raises(ConfigurationError):
        build_provider(settings)
