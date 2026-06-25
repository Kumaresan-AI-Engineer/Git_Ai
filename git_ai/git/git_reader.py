"""Reads the staged diff, summary, and file list from the repository."""

from __future__ import annotations

from git_ai.git.runner import GitRunner


class GitReader:
    """Reads staged changes in the forms needed to build a prompt."""

    def __init__(self, runner: GitRunner, *, max_diff_chars: int = 12000) -> None:
        self._runner = runner
        self._max_diff_chars = max_diff_chars

    def staged_diff(self) -> str:
        """Return ``git diff --cached``, truncated to ``max_diff_chars``."""
        diff = self._runner.run("diff", "--cached")
        return self._truncate(diff)

    def staged_stat(self) -> str:
        """Return ``git diff --cached --stat``."""
        return self._runner.run("diff", "--cached", "--stat")

    def staged_file_names(self) -> list[str]:
        """Return ``git diff --cached --name-only`` as a clean list."""
        out = self._runner.run("diff", "--cached", "--name-only")
        return [line.strip() for line in out.splitlines() if line.strip()]

    def _truncate(self, diff: str) -> str:
        """Trim oversized diffs so prompts stay within model limits."""
        if len(diff) <= self._max_diff_chars:
            return diff
        omitted = len(diff) - self._max_diff_chars
        head = diff[: self._max_diff_chars]
        return f"{head}\n\n... [diff truncated: {omitted} more characters omitted] ..."
