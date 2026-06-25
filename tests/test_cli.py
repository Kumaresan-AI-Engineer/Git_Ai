"""Tests for the Typer CLI, with the service layer faked out."""

from __future__ import annotations

import pytest
from typer.testing import CliRunner

from git_ai import cli as cli_module
from git_ai.cli import app
from git_ai.models.commit import CommitMessage, GitContext
from git_ai.utils.errors import NoStagedChangesError, NotAGitRepositoryError

runner = CliRunner()


class FakeService:
    """A stand-in for :class:`CommitService` used by the CLI tests."""

    def __init__(self, *, context=None, message=None, raise_on_gather=None) -> None:
        self._context = context
        self._message = message
        self._raise = raise_on_gather
        self.committed: CommitMessage | None = None
        self.generate_calls = 0

    def gather_context(self, *, learn_style: bool = True) -> GitContext:
        if self._raise is not None:
            raise self._raise
        return self._context

    def generate_message(self, context: GitContext) -> CommitMessage:
        self.generate_calls += 1
        return self._message

    def commit(self, message: CommitMessage) -> str:
        self.committed = message
        return f"[main 1a2b3c4] {message.subject}"


@pytest.fixture
def patch_service(monkeypatch: pytest.MonkeyPatch):
    """Install a FakeService and return a setter the test can call."""

    def _install(service: FakeService) -> FakeService:
        monkeypatch.setattr(
            cli_module.CommitService,
            "from_settings",
            classmethod(lambda cls, *args, **kwargs: service),
        )
        return service

    return _install


def _context() -> GitContext:
    return GitContext(
        branch="main",
        staged_files=["a.py"],
        diff="diff --git a/a.py b/a.py\n+x = 1",
        stat=" a.py | 1 +",
        recent_commits=[],
    )


def test_version_flag() -> None:
    result = runner.invoke(app, ["--version"])
    assert result.exit_code == 0
    assert "git-ai" in result.output


def test_commit_not_a_repository(patch_service) -> None:
    patch_service(FakeService(raise_on_gather=NotAGitRepositoryError()))
    result = runner.invoke(app, ["commit"])
    assert result.exit_code == 1
    assert "not a git repository" in result.output.lower()


def test_commit_no_staged_changes(patch_service) -> None:
    patch_service(FakeService(raise_on_gather=NoStagedChangesError()))
    result = runner.invoke(app, ["commit"])
    assert result.exit_code == 1
    assert "no staged changes" in result.output.lower()


def test_commit_with_yes_autocommits(patch_service) -> None:
    message = CommitMessage("feat: add a")
    service = patch_service(FakeService(context=_context(), message=message))
    result = runner.invoke(app, ["commit", "--yes"])
    assert result.exit_code == 0, result.output
    assert service.committed is message
    assert "feat: add a" in result.output


def test_commit_cancel_does_not_commit(patch_service) -> None:
    service = patch_service(FakeService(context=_context(), message=CommitMessage("feat: add a")))
    result = runner.invoke(app, ["commit"], input="c\n")
    assert result.exit_code == 0
    assert service.committed is None
    assert "nothing was committed" in result.output.lower()


def test_commit_choosing_commit_interactively(patch_service) -> None:
    message = CommitMessage("fix: bug")
    service = patch_service(FakeService(context=_context(), message=message))
    result = runner.invoke(app, ["commit"], input="y\n")
    assert result.exit_code == 0
    assert service.committed is message


def test_dry_run_generates_without_committing(patch_service) -> None:
    service = patch_service(FakeService(context=_context(), message=CommitMessage("chore: x")))
    result = runner.invoke(app, ["commit", "--dry-run"])
    assert result.exit_code == 0
    assert service.committed is None
    assert service.generate_calls == 1
    assert "dry run" in result.output.lower()


def test_regenerate_then_commit(patch_service) -> None:
    message = CommitMessage("feat: thing")
    service = patch_service(FakeService(context=_context(), message=message))
    # Regenerate once, then commit.
    result = runner.invoke(app, ["commit"], input="r\ny\n")
    assert result.exit_code == 0
    assert service.generate_calls == 2
    assert service.committed is message
