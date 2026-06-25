"""Git integration layer.

A single :class:`~git_ai.git.runner.GitRunner` performs subprocess calls; the
focused reader/writer classes each own one responsibility on top of it.
"""

from __future__ import annotations

from git_ai.git.git_commit import GitCommitter
from git_ai.git.git_history import GitHistory
from git_ai.git.git_reader import GitReader
from git_ai.git.git_status import GitStatus
from git_ai.git.runner import GitRunner

__all__ = [
    "GitCommitter",
    "GitHistory",
    "GitReader",
    "GitRunner",
    "GitStatus",
]
