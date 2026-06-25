"""Centralised logging configuration.

Logging is opt-in and quiet by default (``WARNING``). The CLI can raise the
level to ``DEBUG`` via ``--verbose``. A :class:`~rich.logging.RichHandler`
keeps log output consistent with the rest of the UI.
"""

from __future__ import annotations

import logging

from rich.logging import RichHandler

_LOGGER_NAME = "git_ai"
_configured = False


def configure_logging(level: str | int = "WARNING") -> None:
    """Configure the root ``git_ai`` logger.

    Idempotent: the handler is attached only once, so repeated calls simply
    adjust the level.

    Args:
        level: A logging level name (e.g. ``"DEBUG"``) or numeric level.
    """
    global _configured

    if isinstance(level, str):
        level = getattr(logging, level.upper(), logging.WARNING)

    logger = logging.getLogger(_LOGGER_NAME)
    logger.setLevel(level)

    if not _configured:
        handler = RichHandler(rich_tracebacks=True, show_time=False, show_path=False)
        handler.setFormatter(logging.Formatter("%(message)s"))
        logger.addHandler(handler)
        logger.propagate = False
        _configured = True


def get_logger(name: str | None = None) -> logging.Logger:
    """Return a child logger under the ``git_ai`` namespace.

    Args:
        name: Optional dotted suffix (e.g. ``"git.runner"``).
    """
    if name:
        return logging.getLogger(f"{_LOGGER_NAME}.{name}")
    return logging.getLogger(_LOGGER_NAME)
