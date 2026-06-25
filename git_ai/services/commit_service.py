"""The commit-generation use case.

``CommitService`` orchestrates the git and AI layers but performs no terminal
I/O, which keeps it fully unit-testable. Concrete dependencies are wired by the
:meth:`CommitService.from_settings` factory; tests inject fakes via ``__init__``.
The AI provider is resolved lazily so cheap repository checks fail before any
API-key validation.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from git_ai.ai.prompt_builder import PromptBuilder
from git_ai.ai.provider import AIProvider, build_provider
from git_ai.config.settings import Settings
from git_ai.git.git_commit import GitCommitter
from git_ai.git.git_history import GitHistory
from git_ai.git.git_reader import GitReader
from git_ai.git.git_status import GitStatus
from git_ai.git.runner import GitRunner
from git_ai.models.commit import CommitMessage, GitContext
from git_ai.utils.errors import ConfigurationError, EmptyDiffError
from git_ai.utils.logging import get_logger

logger = get_logger("services.commit")


class CommitService:
    """Coordinates reading the repository, generating, and committing."""

    def __init__(
        self,
        *,
        status: GitStatus,
        reader: GitReader,
        history: GitHistory,
        committer: GitCommitter,
        prompt_builder: PromptBuilder,
        settings: Settings,
        provider: AIProvider | None = None,
        provider_factory: Callable[[], AIProvider] | None = None,
    ) -> None:
        self._status = status
        self._reader = reader
        self._history = history
        self._committer = committer
        self._prompt_builder = prompt_builder
        self._settings = settings
        self._provider = provider
        self._provider_factory = provider_factory

    @classmethod
    def from_settings(
        cls,
        settings: Settings,
        *,
        cwd: str | Path | None = None,
        provider: AIProvider | None = None,
    ) -> CommitService:
        """Wire concrete dependencies from ``settings``.

        Args:
            settings: Loaded application settings.
            cwd: Repository path; defaults to the current working directory.
            provider: An explicit provider (mainly for testing). When omitted,
                the provider is built lazily on first use.
        """
        runner = GitRunner(cwd)
        return cls(
            status=GitStatus(runner),
            reader=GitReader(runner, max_diff_chars=settings.max_diff_chars),
            history=GitHistory(runner),
            committer=GitCommitter(runner),
            prompt_builder=PromptBuilder(),
            settings=settings,
            provider=provider,
            provider_factory=lambda: build_provider(settings),
        )

    def gather_context(self, *, learn_style: bool = True) -> GitContext:
        """Validate the repository and collect everything needed for a prompt.

        Raises:
            NotAGitRepositoryError: If not inside a git repository.
            NoStagedChangesError: If nothing is staged.
            EmptyDiffError: If the staged diff has no content.
        """
        self._status.ensure_repository()
        self._status.ensure_staged_changes()

        files = self._reader.staged_file_names()
        diff = self._reader.staged_diff()
        stat = self._reader.staged_stat()
        if not diff.strip():
            raise EmptyDiffError()

        recent = (
            self._history.recent_commit_subjects(self._settings.history_limit)
            if learn_style
            else []
        )
        branch = self._status.current_branch()
        logger.debug("Gathered context: branch=%s files=%d", branch, len(files))
        return GitContext(
            branch=branch,
            staged_files=files,
            diff=diff,
            stat=stat,
            recent_commits=recent,
        )

    def generate_message(self, context: GitContext) -> CommitMessage:
        """Generate a commit message for ``context`` via the AI provider."""
        provider = self._ensure_provider()
        system_prompt = self._prompt_builder.build_system_prompt()
        user_prompt = self._prompt_builder.build_user_prompt(context)
        logger.debug("Requesting message from provider '%s'", getattr(provider, "name", "?"))
        raw = provider.generate(system_prompt, user_prompt)
        return CommitMessage.from_raw(raw)

    def commit(self, message: CommitMessage | str) -> str:
        """Create the commit and return git's output."""
        text = message.content if isinstance(message, CommitMessage) else str(message)
        return self._committer.commit(text)

    def _ensure_provider(self) -> AIProvider:
        if self._provider is None:
            if self._provider_factory is None:  # pragma: no cover - defensive
                raise ConfigurationError("No AI provider is configured.")
            self._provider = self._provider_factory()
        return self._provider
