"""Alembic environment.

The migration URL comes from OAK_MIGRATION_DATABASE_URL, or from
``config.attributes["migration_url"]`` when a test drives Alembic. Either way it must name this
module's own database, and is checked before any connection is attempted. Offline mode
(``alembic upgrade head --sql``) prints SQL and opens no connection.

A test may also pass an open ``connection`` so that its changes can be rolled back. Only the
test database is accepted that way.
"""

from __future__ import annotations

from logging.config import fileConfig

from alembic import context
from sqlalchemy import Connection, create_engine, pool

import oak_receivables.models  # noqa: F401  # registers every table on Base.metadata
from oak_receivables.config import APP_DATABASE, TEST_DATABASE, Settings, check_database_url
from oak_receivables.db import Base

config = context.config
if config.config_file_name is not None and not config.attributes.get("skip_logging_config"):
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def _migration_url() -> str:
    url = config.attributes.get("migration_url")
    if not url:
        url = Settings().migration_database_url
    if not url:
        raise SystemExit(
            "OAK_MIGRATION_DATABASE_URL is not set. Copy backend\\.env.example to backend\\.env "
            "and fill it in. Nothing was changed."
        )
    return check_database_url(
        str(url),
        allowed=frozenset({APP_DATABASE, TEST_DATABASE}),
        name="OAK_MIGRATION_DATABASE_URL",
    )


def run_migrations_offline() -> None:
    context.configure(
        url=_migration_url(),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def _run_on(connection: Connection) -> None:
    context.configure(connection=connection, target_metadata=target_metadata, compare_type=True)
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    supplied: Connection | None = config.attributes.get("connection")
    if supplied is not None:
        if supplied.engine.url.database != TEST_DATABASE:
            raise SystemExit("A supplied connection must be to the test database.")
        _run_on(supplied)
        return
    engine = create_engine(_migration_url(), poolclass=pool.NullPool, hide_parameters=True)
    with engine.connect() as connection:
        _run_on(connection)
    engine.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
