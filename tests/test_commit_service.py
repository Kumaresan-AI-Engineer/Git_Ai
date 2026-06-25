"""Tests for the CommitService orchestration and the CommitMessage model."""

from __future__ import annotations

import pytest

from git_ai.ai.prompt_builder import PromptBuilder
from git_ai.config.settings import Settings
from git_ai.git.git_commit import GitCommitter
from git_ai.git.git_history import GitHistory
from git_ai.git.git_reader import GitReader
from git_ai.git.git_status import GitStatus
from git_ai.models.commit import CommitMessage
from git_ai.services.commit_service import CommitService
from git_ai.utils.errors import EmptyDiffError, NoStagedChangesError, NotAGitRepositoryError
from tests.conftest import StubRunner


class RecordingProvider:
    def __init__(self, output: str) -> None:
        self.output = output
        self.calls: list[tuple[str, str]] = []

    def generate(self, system_prompt: str, user_prompt: str) -> str:
        self.calls.append((system_prompt, user_prompt))
        return self.output


def _service(runner: StubRunner, provider) -> CommitService:
    return CommitService(
        status=GitStatus(runner),
        reader=GitReader(runner),
        history=GitHistory(runner),
        committer=GitCommitter(runner),
        prompt_builder=PromptBuilder(),
        settings=Settings(gemini_api_key="k"),
        provider=provider,
    )


def _staged_runner(**extra_status) -> StubRunner:
    status_map = {
        ("rev-parse", "--is-inside-work-tree"): (0, "true\n", ""),
        ("branch", "--show-current"): (0, "main\n", ""),
        ("log", "-100", "--pretty=format:%s"): (0, "feat: prior\n", ""),
    }
    status_map.update(extra_status)
    run_map = {
        ("diff", "--cached", "--name-only"): "a.py\n",
        ("diff", "--cached"): "diff --git a/a.py b/a.py\n+x = 1",
        ("diff", "--cached", "--stat"): " a.py | 1 +",
    }
    return StubRunner(run_map=run_map, status_map=status_map)


def test_gather_context_happy_path() -> None:
    service = _service(_staged_runner(), RecordingProvider("feat: x"))
    context = service.gather_context()
    assert context.branch == "main"
    assert context.staged_files == ["a.py"]
    assert context.recent_commits == ["feat: prior"]


def test_gather_context_no_repo() -> None:
    runner = StubRunner(status_map={("rev-parse", "--is-inside-work-tree"): (128, "", "fatal")})
    service = _service(runner, RecordingProvider("x"))
    with pytest.raises(NotAGitRepositoryError):
        service.gather_context()


def test_gather_context_no_staged() -> None:
    runner = StubRunner(
        status_map={("rev-parse", "--is-inside-work-tree"): (0, "true\n", "")},
        run_map={("diff", "--cached", "--name-only"): ""},
    )
    service = _service(runner, RecordingProvider("x"))
    with pytest.raises(NoStagedChangesError):
        service.gather_context()


def test_gather_context_empty_diff() -> None:
    runner = _staged_runner()
    runner.run_map[("diff", "--cached")] = "   "
    service = _service(runner, RecordingProvider("x"))
    with pytest.raises(EmptyDiffError):
        service.gather_context()


def test_no_history_skips_style_learning() -> None:
    service = _service(_staged_runner(), RecordingProvider("x"))
    context = service.gather_context(learn_style=False)
    assert context.recent_commits == []


def test_generate_message_uses_provider_and_strips_fences() -> None:
    provider = RecordingProvider("```\nfeat(auth): add login\n```")
    service = _service(_staged_runner(), provider)
    context = service.gather_context()
    message = service.generate_message(context)
    assert isinstance(message, CommitMessage)
    assert message.content == "feat(auth): add login"
    assert len(provider.calls) == 1


def test_commit_delegates_to_committer() -> None:
    runner = _staged_runner()
    runner.run_map[("commit", "-m", "feat: x")] = "[main abc] feat: x"
    service = _service(runner, RecordingProvider("x"))
    output = service.commit(CommitMessage("feat: x"))
    assert "feat: x" in output
    assert ("commit", "-m", "feat: x") in runner.calls


# --- CommitMessage model --------------------------------------------------- #
def test_commit_message_subject_and_body() -> None:
    message = CommitMessage("feat(x): summary\n\n- detail one\n- detail two")
    assert message.subject == "feat(x): summary"
    assert "detail one" in message.body


def test_commit_message_detects_breaking_via_bang() -> None:
    assert CommitMessage("feat(api)!: drop v1").is_breaking is True


def test_commit_message_detects_breaking_via_footer() -> None:
    assert CommitMessage("feat: x\n\nBREAKING CHANGE: removed y").is_breaking is True


def test_commit_message_not_breaking() -> None:
    assert CommitMessage("feat(api): add v2").is_breaking is False


def test_from_raw_strips_language_fence() -> None:
    message = CommitMessage.from_raw("```text\nfix: thing\n```")
    assert message.content == "fix: thing"
