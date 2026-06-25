"""Reads recent commit history, used to learn the repository's style."""

from __future__ import annotations

from git_ai.git.runner import GitRunner


class GitHistory:
    """Provides recent commit subjects for style learning."""

    def __init__(self, runner: GitRunner) -> None:
        self._runner = runner

    def recent_commit_subjects(self, limit: int = 100) -> list[str]:
        """Return up to ``limit`` recent commit subject lines.

        Returns an empty list when ``limit`` is zero or the repository has no
        commits yet (an unborn branch), so callers never have to special-case
        a fresh repository.
        """
        if limit <= 0:
            return []
        code, out, _ = self._runner.run_status("log", f"-{limit}", "--pretty=format:%s")
        if code != 0:
            return []
        return [line.strip() for line in out.splitlines() if line.strip()]
