"""Repository state inspection: is this a repo, and is anything staged?"""

from __future__ import annotations

from git_ai.git.runner import GitRunner
from git_ai.utils.errors import NoStagedChangesError, NotAGitRepositoryError


class GitStatus:
    """Answers questions about the repository's current state."""

    def __init__(self, runner: GitRunner) -> None:
        self._runner = runner

    def is_git_repository(self) -> bool:
        """Return True when the working directory is inside a git work tree."""
        code, out, _ = self._runner.run_status("rev-parse", "--is-inside-work-tree")
        return code == 0 and out.strip() == "true"

    def ensure_repository(self) -> None:
        """Raise :class:`NotAGitRepositoryError` if not inside a repository."""
        if not self.is_git_repository():
            raise NotAGitRepositoryError()

    def staged_files(self) -> list[str]:
        """Return the list of files with staged changes."""
        out = self._runner.run("diff", "--cached", "--name-only")
        return [line.strip() for line in out.splitlines() if line.strip()]

    def has_staged_changes(self) -> bool:
        """Return True when at least one file is staged."""
        return bool(self.staged_files())

    def ensure_staged_changes(self) -> None:
        """Raise :class:`NoStagedChangesError` when nothing is staged."""
        if not self.has_staged_changes():
            raise NoStagedChangesError()

    def current_branch(self) -> str:
        """Return the current branch name, or ``"HEAD"`` when detached/unborn."""
        code, out, _ = self._runner.run_status("branch", "--show-current")
        branch = out.strip() if code == 0 else ""
        return branch or "HEAD"
