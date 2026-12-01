"""Test fixtures.

Ordinary tests never read a developer's real settings. Database tests read only the two
OAK_TEST_* addresses, which can name only the test database. Each database test runs inside a
transaction that is rolled back, so it leaves no rows behind.
"""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import Connection, create_engine, pool

from oak_receivables.config import ENV_FILE, Settings

ALEMBIC_INI = Path(__file__).resolve().parents[1] / "alembic.ini"
ENV_NAMES = (
    "OAK_ENV",
    "OAK_DATABASE_URL",
    "OAK_MIGRATION_DATABASE_URL",
    "OAK_TEST_DATABASE_URL",
    "OAK_TEST_APP_DATABASE_URL",
    "OAK_ANTHROPIC_API_KEY",
    "OAK_AI_PROVIDER",
)


@pytest.fixture(autouse=True)
def isolated_settings(monkeypatch: pytest.MonkeyPatch) -> None:
    # pytest sets up session fixtures first, so test_database has already read its settings.
    for name in ENV_NAMES:
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setitem(Settings.model_config, "env_file", None)


@pytest.fixture(scope="session")
def test_database() -> tuple[str, str]:
    """Upgrade the test database to the latest tables and return (owner URL, app URL)."""
    settings = Settings(_env_file=ENV_FILE)
    owner, app = settings.test_database_url, settings.test_app_database_url
    if not owner or not app:
        pytest.skip("database tests need OAK_TEST_DATABASE_URL and OAK_TEST_APP_DATABASE_URL")
    config = Config(str(ALEMBIC_INI))
    config.attributes["skip_logging_config"] = True
    config.attributes["migration_url"] = owner
    command.upgrade(config, "head")
    return owner, app


def _rolled_back(url: str) -> Iterator[Connection]:
    engine = create_engine(url, poolclass=pool.NullPool)
    with engine.connect() as connection:
        transaction = connection.begin()
        try:
            yield connection
        finally:
            transaction.rollback()
    engine.dispose()


@pytest.fixture
def owner_connection(test_database: tuple[str, str]) -> Iterator[Connection]:
    yield from _rolled_back(test_database[0])


@pytest.fixture
def app_connection(test_database: tuple[str, str]) -> Iterator[Connection]:
    yield from _rolled_back(test_database[1])
