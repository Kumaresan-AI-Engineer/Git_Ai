"""Builds the system and user prompts sent to the AI provider.

The system prompt carries the static Conventional Commits rules (loaded from a
packaged template). The user prompt carries the dynamic context: the diff,
file list, branch, and — for style learning — a sample of recent commits.
"""

from __future__ import annotations

import re
from importlib import resources

from git_ai.models.commit import CONVENTIONAL_TYPES, GitContext

#: Matches a Conventional Commit subject, e.g. ``feat(api)!: add thing``.
_CONVENTIONAL_RE = re.compile(
    rf"^(?:{'|'.join(CONVENTIONAL_TYPES)})(?:\([^)]+\))?!?: .+"
)

#: How many recent commits to show the model as a style sample.
_STYLE_SAMPLE_SIZE = 20

#: Fraction of sampled commits that must be conventional to call the repo
#: "consistently conventional".
_CONVENTIONAL_THRESHOLD = 0.6


class PromptBuilder:
    """Constructs prompts from a :class:`GitContext`."""

    def __init__(self, system_template: str | None = None) -> None:
        self._system_template = (system_template or self._load_default_template()).strip()

    @staticmethod
    def _load_default_template() -> str:
        """Load the packaged system-prompt template."""
        return (
            resources.files("git_ai.prompts")
            .joinpath("commit_system.md")
            .read_text(encoding="utf-8")
        )

    def build_system_prompt(self) -> str:
        """Return the static system prompt."""
        return self._system_template

    def build_user_prompt(self, context: GitContext) -> str:
        """Return the dynamic user prompt for the given context."""
        sections: list[str] = [f"Current branch: {context.branch}"]

        files = "\n".join(f"- {name}" for name in context.staged_files) or "- (none)"
        sections.append(f"Changed files:\n{files}")

        if context.stat.strip():
            sections.append(f"Diff stat:\n{context.stat.strip()}")

        style = self._style_guidance(context.recent_commits)
        if style:
            sections.append(style)

        diff = context.diff.strip() or "(empty)"
        sections.append(f"Staged diff:\n```diff\n{diff}\n```")

        sections.append(
            "Write the commit message now. Output ONLY the commit message text, "
            "with no explanations and no surrounding code fences."
        )
        return "\n\n".join(sections)

    def _style_guidance(self, recent_commits: list[str]) -> str:
        """Build the style-learning section from recent commit subjects."""
        if not recent_commits:
            return ""

        sample = recent_commits[:_STYLE_SAMPLE_SIZE]
        conventional = sum(1 for subject in sample if _CONVENTIONAL_RE.match(subject))
        ratio = conventional / len(sample)

        lines = [
            "Recent commit messages from this repository "
            "(mirror their style, scope vocabulary, and tone):"
        ]
        lines.extend(f"- {subject}" for subject in sample)

        if ratio >= _CONVENTIONAL_THRESHOLD:
            lines.append(
                "This repository consistently uses Conventional Commits; "
                "match that convention strictly."
            )
        else:
            lines.append(
                "This repository's history is mixed; still produce a valid "
                "Conventional Commit, but keep the wording close to the samples above."
            )
        return "\n".join(lines)
