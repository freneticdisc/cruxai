"""Fixtures that keep tests away from the real user directories."""

from pathlib import Path

import pytest


@pytest.fixture(autouse=True)
def isolated_dirs(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Set the configuration and cache directories to tmp_path. Remove CRUXAI_CONFIG."""
    config_dir = tmp_path / "config"
    cache_dir = tmp_path / "cache"
    monkeypatch.setattr("cruxai.config.user_config_dir", lambda appname: str(config_dir))
    monkeypatch.setattr("cruxai.config.user_cache_dir", lambda appname: str(cache_dir))
    monkeypatch.delenv("CRUXAI_CONFIG", raising=False)
