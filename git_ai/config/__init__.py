"""Application configuration loaded from the environment and ``.env``."""

from __future__ import annotations

from git_ai.config.settings import Settings, load_settings

__all__ = ["Settings", "load_settings"]
