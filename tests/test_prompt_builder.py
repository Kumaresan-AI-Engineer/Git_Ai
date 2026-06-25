"""Tests for prompt construction and style learning."""

from __future__ import annotations

from git_ai.ai.prompt_builder import PromptBuilder
from git_ai.models.commit import GitContext


def _context(**overrides) -> GitContext:
    base = dict(
        branch="main",
        staged_files=["git_ai/auth/login.py"],
        diff="diff --git a/login.py b/login.py\n+token = refresh()",
        stat=" git_ai/auth/login.py | 1 +",
        recent_commits=[],
    )
    base.update(overrides)
    return GitContext(**base)


def test_system_prompt_lists_conventional_types() -> None:
    system = PromptBuilder().build_system_prompt()
    for commit_type in ("feat", "fix", "refactor", "chore"):
        assert commit_type in system
    assert "72" in system
    assert "BREAKING CHANGE" in system


def test_user_prompt_includes_diff_files_and_branch() -> None:
    prompt = PromptBuilder().build_user_prompt(_context())
    assert "git_ai/auth/login.py" in prompt
    assert "diff --git" in prompt
    assert "main" in prompt


def test_style_section_omitted_without_history() -> None:
    prompt = PromptBuilder().build_user_prompt(_context(recent_commits=[]))
    assert "Recent commit messages" not in prompt


def test_style_section_detects_conventional_repo() -> None:
    commits = ["feat(x): a", "fix(y): b", "chore: c"] * 5
    prompt = PromptBuilder().build_user_prompt(_context(recent_commits=commits))
    assert "Recent commit messages" in prompt
    assert "consistently uses Conventional Commits" in prompt


def test_style_section_detects_mixed_repo() -> None:
    commits = ["update stuff", "wip", "more changes", "asdf"] * 5
    prompt = PromptBuilder().build_user_prompt(_context(recent_commits=commits))
    assert "history is mixed" in prompt


def test_accepts_custom_template() -> None:
    builder = PromptBuilder(system_template="CUSTOM RULES")
    assert builder.build_system_prompt() == "CUSTOM RULES"
