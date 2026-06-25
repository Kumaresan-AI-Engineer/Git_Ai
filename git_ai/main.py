"""Console-script entry point.

The packaging ``[project.scripts]`` table points ``git-ai`` at :func:`main`.
"""

from __future__ import annotations

from git_ai.cli import app


def main() -> None:
    """Run the Typer application."""
    app()


if __name__ == "__main__":
    main()
