"""All Rich rendering lives here, behind a single ``ConsoleUI`` facade.

Keeping presentation in one place lets the service and domain layers stay free
of any terminal concerns and makes the interaction points easy to reason about.
"""

from __future__ import annotations

import contextlib
import os
import shlex
import shutil
import subprocess
import tempfile
from collections.abc import Iterator

from rich.console import Console
from rich.panel import Panel
from rich.prompt import Prompt
from rich.syntax import Syntax
from rich.table import Table
from rich.text import Text

from git_ai import __version__
from git_ai.models.commit import CommitAction, CommitMessage, GitContext

_ACTION_BY_KEY = {
    "y": CommitAction.COMMIT,
    "e": CommitAction.EDIT,
    "r": CommitAction.REGENERATE,
    "c": CommitAction.CANCEL,
}

#: Nicer glyphs used when the output stream can encode them (e.g. UTF-8).
_FANCY_SYMBOLS = {"ok": "✓", "err": "✗", "info": "ℹ", "warn": "⚠", "dot": "·"}
#: ASCII fallbacks for legacy code pages such as cp1252 on Windows consoles.
_ASCII_SYMBOLS = {"ok": "+", "err": "x", "info": "i", "warn": "!", "dot": "-"}


def _supports_unicode(file: object) -> bool:
    """Return True when ``file``'s encoding can represent the fancy glyphs."""
    encoding = getattr(file, "encoding", None) or "ascii"
    try:
        "".join(_FANCY_SYMBOLS.values()).encode(encoding)
    except (UnicodeEncodeError, LookupError):
        return False
    return True


class ConsoleUI:
    """A small, intention-revealing wrapper around :class:`rich.console.Console`."""

    def __init__(self, console: Console | None = None) -> None:
        self.console = console or Console()
        self._sym = _FANCY_SYMBOLS if _supports_unicode(self.console.file) else _ASCII_SYMBOLS

    # --- banners & messages ------------------------------------------------ #
    def banner(self) -> None:
        """Print the welcome banner."""
        body = Text.assemble(
            ("git-ai", "bold cyan"),
            "\n",
            (f"AI-powered Conventional Commits {self._sym['dot']} v{__version__}", "dim"),
        )
        self.console.print(Panel.fit(body, border_style="cyan", padding=(0, 2)))

    def print_error(self, message: str, hint: str | None = None) -> None:
        """Print a red error line with an optional hint."""
        self.console.print(f"[bold red]{self._sym['err']} Error:[/] {message}")
        if hint:
            self.console.print(f"  [yellow]hint:[/] {hint}")

    def print_success(self, message: str) -> None:
        self.console.print(f"[bold green]{self._sym['ok']}[/] {message}")

    def print_warning(self, message: str) -> None:
        self.console.print(f"[yellow]{self._sym['warn']}[/] {message}")

    def print_info(self, message: str) -> None:
        self.console.print(f"[cyan]{self._sym['info']}[/] {message}")

    # --- context display --------------------------------------------------- #
    def show_context(self, context: GitContext) -> None:
        """Render a compact summary of the staged changes."""
        table = Table(show_header=True, header_style="bold magenta", expand=False)
        table.add_column("Branch", style="cyan")
        table.add_column("Staged files", justify="right", style="green")
        table.add_row(context.branch, str(context.file_count))
        self.console.print(table)

        if context.stat.strip():
            self.console.print(
                Panel(
                    Syntax(context.stat.strip(), "diff", theme="ansi_dark", word_wrap=True),
                    title="diff --stat",
                    border_style="blue",
                    padding=(0, 1),
                )
            )

    def show_diff(self, context: GitContext) -> None:
        """Render the full staged diff with syntax highlighting."""
        if context.diff.strip():
            self.console.print(
                Panel(
                    Syntax(context.diff, "diff", theme="ansi_dark", word_wrap=True),
                    title="staged diff",
                    border_style="blue",
                )
            )

    def show_commit_message(self, message: CommitMessage) -> None:
        """Render the proposed commit message inside a highlighted panel."""
        title = "Proposed commit message"
        border = "magenta"
        if message.is_breaking:
            title = f"{self._sym['warn']} Proposed commit message (BREAKING CHANGE)"
            border = "red"
        self.console.print(
            Panel(Text(message.content), title=title, border_style=border, padding=(1, 2))
        )

    # --- interaction ------------------------------------------------------- #
    @contextlib.contextmanager
    def spinner(self, description: str) -> Iterator[None]:
        """Show an animated spinner for the duration of the ``with`` block."""
        with self.console.status(f"[bold cyan]{description}", spinner="dots"):
            yield

    def ask_action(self) -> CommitAction:
        """Prompt the user to choose what to do with the generated message."""
        self.console.print("\n[bold]What would you like to do?[/]")
        self.console.print(
            "  [green]\\[Y][/] Commit   [yellow]\\[E][/] Edit   "
            "[cyan]\\[R][/] Regenerate   [red]\\[C][/] Cancel"
        )
        choice = Prompt.ask(
            "Choose",
            choices=list(_ACTION_BY_KEY),
            default="y",
            show_choices=False,
        ).lower()
        return _ACTION_BY_KEY[choice]

    def edit_message(self, initial: str) -> str | None:
        """Open the user's editor to edit ``initial``.

        The editor is resolved from ``GIT_EDITOR``/``VISUAL``/``EDITOR`` with a
        sensible per-platform fallback. Full-line comments (starting with
        ``#``) are stripped, mirroring git's own behaviour.

        Returns:
            The edited text, or ``None`` if no editor is available, the editor
            fails, or the message is left unchanged.
        """
        editor = _resolve_editor()
        if editor is None:
            self.print_warning("No editor found (set $EDITOR). Keeping the current message.")
            return None

        with tempfile.NamedTemporaryFile(
            "w", suffix=".gitcommit.txt", delete=False, encoding="utf-8"
        ) as handle:
            handle.write(initial)
            temp_path = handle.name

        try:
            result = subprocess.run([*editor, temp_path])
            if result.returncode != 0:
                self.print_warning("Editor exited with an error. Keeping the current message.")
                return None
            with open(temp_path, encoding="utf-8") as handle:
                edited = handle.read()
        finally:
            with contextlib.suppress(OSError):
                os.unlink(temp_path)

        cleaned = "\n".join(
            line for line in edited.splitlines() if not line.lstrip().startswith("#")
        ).strip()
        if not cleaned or cleaned == initial.strip():
            return None
        return cleaned


def _resolve_editor() -> list[str] | None:
    """Resolve the user's preferred editor as a command argv list."""
    for variable in ("GIT_EDITOR", "VISUAL", "EDITOR"):
        value = os.environ.get(variable)
        if value:
            return shlex.split(value, posix=os.name != "nt")
    if os.name == "nt":
        return ["notepad"]
    for candidate in ("nano", "vim", "vi"):
        if shutil.which(candidate):
            return [candidate]
    return None
