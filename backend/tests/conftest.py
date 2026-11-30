"""Tests never read a developer's real settings."""

from __future__ import annotations

import pytest

from oak_receivables.config import Settings


@pytest.fixture(autouse=True)
def isolated_settings(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in ("OAK_ENV", "OAK_DATABASE_URL", "OAK_MIGRATION_DATABASE_URL"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setitem(Settings.model_config, "env_file", None)
