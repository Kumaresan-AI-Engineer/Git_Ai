"""Core domain value objects.

These types are intentionally free of any I/O so they can be constructed and
asserted against directly in unit tests.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum

#: The Conventional Commit types supported by the prompt and validation.
CONVENTIONAL_TYPES: tuple[str, ...] = (
    "feat",
    "fix",
    "docs",
    "style",
    "refactor",
    "test",
    "perf",
    "build",
    "ci",
    "chore",
)


@dataclass(frozen=True)
class GitContext:
    """An immutable snapshot of the staged state used to build a prompt.

    Attributes:
        branch: The current branch name.
        staged_files: Paths of files with staged changes.
        diff: The (possibly truncated) ``git diff --cached`` output.
        stat: The ``git diff --cached --stat`` summary.
        recent_commits: Recent commit subjects used for style learning.
    """

    branch: str
    staged_files: list[str]
    diff: str
    stat: str
    recent_commits: list[str] = field(default_factory=list)

    @property
    def file_count(self) -> int:
        """Number of files with staged changes."""
        return len(self.staged_files)

    @property
    def is_empty(self) -> bool:
        """True when there is no usable staged content."""
        return not self.diff.strip() and not self.staged_files


@dataclass
class CommitMessage:
    """A generated (or edited) commit message.

    The ``content`` holds the full message: a subject line, an optional blank
    line, and an optional body.
    """

    content: str

    def __post_init__(self) -> None:
        self.content = self.content.strip()

    @classmethod
    def from_raw(cls, raw: str) -> CommitMessage:
        """Build a message from raw model output, stripping markdown fences.

        LLMs occasionally wrap their answer in a ```` ``` ```` code fence; this
        normaliser removes it so the message commits cleanly.
        """
        text = raw.strip()
        if text.startswith("```"):
            lines = text.splitlines()
            lines = lines[1:]  # drop opening fence (e.g. ``` or ```text)
            if lines and lines[-1].strip().startswith("```"):
                lines = lines[:-1]  # drop closing fence
            text = "\n".join(lines).strip()
        return cls(content=text)

    @property
    def subject(self) -> str:
        """The first line of the message."""
        return self.content.splitlines()[0].strip() if self.content else ""

    @property
    def body(self) -> str:
        """Everything after the subject line, trimmed."""
        lines = self.content.splitlines()
        return "\n".join(lines[1:]).strip() if len(lines) > 1 else ""

    @property
    def is_breaking(self) -> bool:
        """True when the message signals a breaking change.

        Detected either via a ``!`` before the colon in the subject
        (e.g. ``feat(api)!: ...``) or a ``BREAKING CHANGE:`` footer.
        """
        subject = self.subject
        prefix = subject.split(":", 1)[0] if ":" in subject else ""
        return "!" in prefix or "BREAKING CHANGE" in self.content

    def __str__(self) -> str:  # pragma: no cover - trivial
        return self.content


class CommitAction(StrEnum):
    """The choices offered to the user after a message is generated."""

    COMMIT = "commit"
    EDIT = "edit"
    REGENERATE = "regenerate"
    CANCEL = "cancel"
