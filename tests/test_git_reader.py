"""Tests for the git reading layer (reader, status, history)."""

from __future__ import annotations

from git_ai.git.git_history import GitHistory
from git_ai.git.git_reader import GitReader
from git_ai.git.git_status import GitStatus
from tests.conftest import StubRunner


def test_staged_file_names_strips_blank_lines() -> None:
    runner = StubRunner({("diff", "--cached", "--name-only"): "a.py\nb.py\n\n"})
    reader = GitReader(runner)
    assert reader.staged_file_names() == ["a.py", "b.py"]


def test_staged_diff_returns_full_output_when_small() -> None:
    runner = StubRunner({("diff", "--cached"): "small diff"})
    reader = GitReader(runner, max_diff_chars=100)
    assert reader.staged_diff() == "small diff"


def test_staged_diff_truncates_large_output() -> None:
    runner = StubRunner({("diff", "--cached"): "x" * 100})
    reader = GitReader(runner, max_diff_chars=10)
    result = reader.staged_diff()
    assert result.startswith("x" * 10)
    assert "truncated" in result


def test_staged_stat_passthrough() -> None:
    runner = StubRunner({("diff", "--cached", "--stat"): " a.py | 2 +-"})
    reader = GitReader(runner)
    assert "a.py" in reader.staged_stat()


def test_is_git_repository_true() -> None:
    runner = StubRunner(status_map={("rev-parse", "--is-inside-work-tree"): (0, "true\n", "")})
    assert GitStatus(runner).is_git_repository() is True


def test_is_git_repository_false_on_error() -> None:
    runner = StubRunner(status_map={("rev-parse", "--is-inside-work-tree"): (128, "", "fatal")})
    assert GitStatus(runner).is_git_repository() is False


def test_has_staged_changes() -> None:
    runner = StubRunner({("diff", "--cached", "--name-only"): "a.py\n"})
    assert GitStatus(runner).has_staged_changes() is True

    empty = StubRunner({("diff", "--cached", "--name-only"): ""})
    assert GitStatus(empty).has_staged_changes() is False


def test_current_branch_falls_back_to_head() -> None:
    runner = StubRunner(status_map={("branch", "--show-current"): (0, "", "")})
    assert GitStatus(runner).current_branch() == "HEAD"

    named = StubRunner(status_map={("branch", "--show-current"): (0, "develop\n", "")})
    assert GitStatus(named).current_branch() == "develop"


def test_recent_commits_empty_on_failure() -> None:
    runner = StubRunner(status_map={("log", "-100", "--pretty=format:%s"): (128, "", "fatal")})
    assert GitHistory(runner).recent_commit_subjects(100) == []


def test_recent_commits_parsed() -> None:
    runner = StubRunner(
        status_map={("log", "-5", "--pretty=format:%s"): (0, "feat: a\nfix: b\n", "")}
    )
    assert GitHistory(runner).recent_commit_subjects(5) == ["feat: a", "fix: b"]


def test_recent_commits_zero_limit_short_circuits() -> None:
    runner = StubRunner()
    assert GitHistory(runner).recent_commit_subjects(0) == []
