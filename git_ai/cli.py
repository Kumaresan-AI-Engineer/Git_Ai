"""Typer command-line interface.

This module is the composition root and interaction loop. It wires settings to
the :class:`CommitService`, drives the Y/E/R/C prompt, and renders results
through :class:`ConsoleUI`. All domain errors are funnelled into friendly
output here, so business logic never deals with exit codes.
"""

from __future__ import annotations

from pathlib import Path

import typer

from git_ai import __version__
from git_ai.config.settings import load_settings
from git_ai.models.commit import CommitAction, CommitMessage, GitContext
from git_ai.services.commit_service import CommitService
from git_ai.ui.console import ConsoleUI
from git_ai.utils.errors import GitAIError
from git_ai.utils.logging import configure_logging, get_logger

logger = get_logger("cli")

app = typer.Typer(
    name="git-ai",
    help="Generate professional Conventional Commit messages from your staged changes.",
    add_completion=False,
    no_args_is_help=True,
    rich_markup_mode="rich",
    pretty_exceptions_enable=False,
)


def _version_callback(value: bool) -> None:
    """Print the version and exit when ``--version`` is supplied."""
    if value:
        typer.echo(f"git-ai {__version__}")
        raise typer.Exit()


@app.callback(invoke_without_command=True)
def main(
    version: bool = typer.Option(
        False,
        "--version",
        help="Show the version and exit.",
        callback=_version_callback,
        is_eager=True,
    ),
) -> None:
    """git-ai — AI-powered Conventional Commits."""


@app.command()
def commit(
    yes: bool = typer.Option(
        False, "--yes", "-y", help="Commit the first generated message without prompting."
    ),
    dry_run: bool = typer.Option(
        False, "--dry-run", help="Generate and display a message but do not commit."
    ),
    show_diff: bool = typer.Option(
        False, "--show-diff", help="Display the full staged diff before generating."
    ),
    no_history: bool = typer.Option(
        False, "--no-history", help="Do not learn the repository's commit style."
    ),
    model: str | None = typer.Option(None, "--model", help="Override the model name."),
    provider: str | None = typer.Option(None, "--provider", help="Override the AI provider."),
    path: Path | None = typer.Option(
        None, "--path", "-C", help="Path to the git repository (defaults to the current directory)."
    ),
    verbose: bool = typer.Option(False, "--verbose", "-v", help="Enable verbose logging."),
) -> None:
    """Analyse staged changes and generate a commit message."""
    settings = load_settings()
    if model:
        settings.model = model
    if provider:
        settings.provider = provider
    if verbose:
        settings.log_level = "DEBUG"
    configure_logging(settings.log_level)

    ui = ConsoleUI()
    ui.banner()

    repo_path = path or Path.cwd()
    service = CommitService.from_settings(settings, cwd=repo_path)

    try:
        _run_commit_workflow(
            ui=ui,
            service=service,
            yes=yes,
            dry_run=dry_run,
            show_diff=show_diff,
            learn_style=not no_history,
        )
    except GitAIError as exc:
        ui.print_error(exc.message, exc.hint)
        raise typer.Exit(code=1) from exc
    except KeyboardInterrupt:  # pragma: no cover - interactive only
        ui.print_warning("Cancelled.")
        raise typer.Exit(code=130) from None
    except Exception as exc:  # noqa: BLE001 - last-resort friendly handler
        logger.exception("Unexpected error during commit")
        ui.print_error(f"Unexpected error: {exc}", hint="Re-run with --verbose for details.")
        raise typer.Exit(code=1) from exc


def _run_commit_workflow(
    *,
    ui: ConsoleUI,
    service: CommitService,
    yes: bool,
    dry_run: bool,
    show_diff: bool,
    learn_style: bool,
) -> None:
    """Drive the interactive generate → confirm → commit loop."""
    with ui.spinner("Analysing staged changes"):
        context: GitContext = service.gather_context(learn_style=learn_style)

    ui.show_context(context)
    if show_diff:
        ui.show_diff(context)

    message = _generate(ui, service, context)

    if dry_run:
        ui.show_commit_message(message)
        ui.print_info("Dry run — no commit was created.")
        return

    while True:
        ui.show_commit_message(message)
        action = CommitAction.COMMIT if yes else ui.ask_action()

        if action is CommitAction.COMMIT:
            with ui.spinner("Creating commit"):
                output = service.commit(message)
            ui.print_success("Commit created.")
            if output:
                ui.print_info(output.splitlines()[0])
            return

        if action is CommitAction.EDIT:
            edited = ui.edit_message(message.content)
            if edited:
                message = CommitMessage.from_raw(edited)
            else:
                ui.print_warning("No changes made to the message.")
            continue

        if action is CommitAction.REGENERATE:
            message = _generate(ui, service, context)
            continue

        # CommitAction.CANCEL
        ui.print_warning("Aborted — nothing was committed.")
        return


def _generate(ui: ConsoleUI, service: CommitService, context: GitContext) -> CommitMessage:
    """Generate a message while showing a spinner."""
    with ui.spinner("Generating commit message"):
        return service.generate_message(context)
