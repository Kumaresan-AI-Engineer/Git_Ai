"""A thin, testable wrapper around the ``git`` executable.

Centralising subprocess handling keeps the higher-level git classes free of
process plumbing and gives tests a single seam to stub.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

from git_ai.utils.errors import GitCommandError
from git_ai.utils.logging import get_logger

logger = get_logger("git.runner")


class GitRunner:
    """Executes git commands within a fixed working directory."""

    def __init__(self, cwd: str | Path | None = None, *, git_executable: str = "git") -> None:
        self.cwd = Path(cwd) if cwd else Path.cwd()
        self.git_executable = git_executable

    def run(self, *args: str, check: bool = True, timeout: float = 30.0) -> str:
        """Run a git command and return its stdout.

        Args:
            *args: Arguments passed to git (without the leading ``git``).
            check: When True, a non-zero exit raises :class:`GitCommandError`.
            timeout: Maximum seconds to wait for the command.

        Returns:
            The command's standard output.

        Raises:
            GitCommandError: If git is missing, times out, or (when ``check``)
                exits non-zero.
        """
        returncode, stdout, stderr = self._invoke(args, timeout)
        if check and returncode != 0:
            raise GitCommandError([self.git_executable, *args], returncode, stderr)
        return stdout

    def run_status(self, *args: str, timeout: float = 30.0) -> tuple[int, str, str]:
        """Run a git command and return ``(returncode, stdout, stderr)``.

        Unlike :meth:`run`, a non-zero exit code never raises; this is useful
        for probing commands such as ``rev-parse`` or ``log`` that legitimately
        fail (for example in a repository without commits).
        """
        return self._invoke(args, timeout)

    def _invoke(self, args: tuple[str, ...], timeout: float) -> tuple[int, str, str]:
        command = [self.git_executable, *args]
        logger.debug("Running %s (cwd=%s)", " ".join(command), self.cwd)
        try:
            result = subprocess.run(
                command,
                cwd=str(self.cwd),
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=timeout,
            )
        except FileNotFoundError as exc:
            raise GitCommandError(command, 127, "git executable not found on PATH") from exc
        except subprocess.TimeoutExpired as exc:
            raise GitCommandError(command, 124, "git command timed out") from exc
        return result.returncode, result.stdout, result.stderr
