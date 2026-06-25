"""Shared pytest fixtures and lightweight test doubles."""

from __future__ import annotations

import pytest

from git_ai.models.commit import CommitMessage, GitContext


class StubRunner:
    """A :class:`~git_ai.git.runner.GitRunner` stand-in driven by a lookup table.

    Args:
        run_map: Maps an args tuple to the stdout string returned by ``run``.
        status_map: Maps an args tuple to a ``(returncode, stdout, stderr)``
            tuple returned by ``run_status``. Unknown keys default to success
            with empty output.
    """

    def __init__(
        self,
        run_map: dict[tuple[str, ...], str] | None = None,
        status_map: dict[tuple[str, ...], tuple[int, str, str]] | None = None,
    ) -> None:
        self.run_map = run_map or {}
        self.status_map = status_map or {}
        self.calls: list[tuple[str, ...]] = []

    def run(self, *args: str, check: bool = True, timeout: float = 30.0) -> str:
        self.calls.append(args)
        return self.run_map.get(args, "")

    def run_status(self, *args: str, timeout: float = 30.0) -> tuple[int, str, str]:
        self.calls.append(args)
        return self.status_map.get(args, (0, "", ""))


@pytest.fixture
def sample_context() -> GitContext:
    """A representative :class:`GitContext` for prompt/CLI tests."""
    return GitContext(
        branch="main",
        staged_files=["git_ai/auth/login.py", "tests/test_login.py"],
        diff=(
            "diff --git a/git_ai/auth/login.py b/git_ai/auth/login.py\n"
            "+def refresh_token():\n+    return jwt.encode(...)\n"
        ),
        stat=" git_ai/auth/login.py | 2 ++\n tests/test_login.py | 5 +++++",
        recent_commits=[],
    )


@pytest.fixture
def sample_message() -> CommitMessage:
    """A simple generated message."""
    return CommitMessage("feat(auth): add JWT refresh token support")
