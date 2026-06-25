"""Creates commits from a generated message."""

from __future__ import annotations

from git_ai.git.runner import GitRunner
from git_ai.utils.errors import GitCommandError


class GitCommitter:
    """Writes commits using the staged changes and a supplied message."""

    def __init__(self, runner: GitRunner) -> None:
        self._runner = runner

    def commit(self, message: str) -> str:
        """Create a commit with ``message`` and return git's output.

        Args:
            message: The full commit message. Embedded newlines are preserved,
                so a subject + blank line + body is committed faithfully.

        Raises:
            GitCommandError: If the message is empty or git refuses the commit.
        """
        if not message.strip():
            raise GitCommandError(["git", "commit"], 1, "refusing to commit an empty message")
        return self._runner.run("commit", "-m", message).strip()
