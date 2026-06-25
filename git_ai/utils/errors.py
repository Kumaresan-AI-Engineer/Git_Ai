"""Domain-specific exceptions for git-ai.

Every error inherits from :class:`GitAIError` and carries a user-facing
``message`` plus an optional ``hint``. The presentation layer renders these
consistently, so internal stack traces never leak to end users.
"""

from __future__ import annotations

from collections.abc import Sequence


class GitAIError(Exception):
    """Base class for all expected, user-facing errors.

    Attributes:
        message: A concise, human-readable description of what went wrong.
        hint: An optional actionable suggestion shown beneath the error.
    """

    #: Hint used when an instance does not supply its own.
    default_hint: str | None = None

    def __init__(self, message: str, *, hint: str | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.hint = hint if hint is not None else self.default_hint

    def __str__(self) -> str:  # pragma: no cover - trivial
        return self.message


# --------------------------------------------------------------------------- #
# Git related
# --------------------------------------------------------------------------- #
class GitError(GitAIError):
    """Base class for git related failures."""


class NotAGitRepositoryError(GitError):
    """Raised when the working directory is not inside a git repository."""

    default_hint = "Run `git init`, or change into an existing repository."

    def __init__(self, message: str = "The current directory is not a Git repository.") -> None:
        super().__init__(message)


class NoStagedChangesError(GitError):
    """Raised when there is nothing in the staging area to commit."""

    default_hint = "Stage changes with `git add <files>` before generating a commit."

    def __init__(self, message: str = "No staged changes were found.") -> None:
        super().__init__(message)


class EmptyDiffError(GitError):
    """Raised when the staged diff is present but empty (e.g. mode-only changes)."""

    default_hint = "Stage meaningful content changes; the staged diff is empty."

    def __init__(self, message: str = "The staged diff is empty.") -> None:
        super().__init__(message)


class GitCommandError(GitError):
    """Raised when an underlying git subprocess exits with a non-zero status."""

    def __init__(self, command: Sequence[str], returncode: int, stderr: str) -> None:
        joined = " ".join(command)
        super().__init__(
            f"git command failed: `{joined}` (exit code {returncode}).",
            hint=stderr.strip() or None,
        )
        self.command = list(command)
        self.returncode = returncode
        self.stderr = stderr


# --------------------------------------------------------------------------- #
# Configuration
# --------------------------------------------------------------------------- #
class ConfigurationError(GitAIError):
    """Raised for invalid, missing, or unsupported configuration."""


# --------------------------------------------------------------------------- #
# AI provider
# --------------------------------------------------------------------------- #
class AIProviderError(GitAIError):
    """Base class for AI provider failures."""


class AIAuthenticationError(AIProviderError):
    """Raised when the provider rejects the supplied credentials."""

    default_hint = "Verify GEMINI_API_KEY in your environment or .env file."


class AITimeoutError(AIProviderError):
    """Raised when a request to the provider exceeds the configured timeout."""

    default_hint = "Check your network connection and try again."


class AIResponseError(AIProviderError):
    """Raised when the provider returns an empty or unusable response."""

    default_hint = "The model returned an unusable response; try regenerating."
