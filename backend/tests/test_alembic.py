"""Alembic is wired up. Offline mode only: no database is contacted."""

from __future__ import annotations

import io
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config

INI = Path(__file__).resolve().parents[1] / "alembic.ini"


def alembic_config(url: str | None, output: io.StringIO) -> Config:
    config = Config(str(INI), output_buffer=output)
    config.attributes["skip_logging_config"] = True
    if url:
        config.attributes["migration_url"] = url
    return config


def test_offline_sql_runs_for_our_database() -> None:
    output = io.StringIO()
    url = "postgresql+psycopg://user:x@localhost:5432/oak_receivables"

    command.upgrade(alembic_config(url, output), "head", sql=True)

    sql = output.getvalue()
    tables = (
        "engagement",
        "period",
        "party",
        "upload",
        "bill",
        "book_balance",
        "engagement_setting",
    )
    for table in tables:
        assert f"CREATE TABLE {table} " in sql
        assert f"GRANT SELECT, INSERT, UPDATE ON TABLE {table} TO oak_receivables_app" in sql
    assert "CREATE TABLE exception_response " in sql
    # Responses can only be added and read, so earlier ones cannot be changed.
    assert "GRANT SELECT, INSERT ON TABLE exception_response TO oak_receivables_app" in sql
    assert "UPDATE ON TABLE exception_response" not in sql
    for table in (
        "confirmation",
        "confirmation_entry",
        "procedure_card",
        "procedure_version",
        "evidence_file",
        "paper_text",
        "paper_signature",
        "reconciliation_reason",
        "confirmation_selection",
        "book_balance_change",
        "setting_change",
    ):
        assert f"CREATE TABLE {table} " in sql
        assert f"GRANT SELECT, INSERT ON TABLE {table} TO oak_receivables_app" in sql
        assert f"UPDATE ON TABLE {table} " not in sql
    assert "DELETE ON TABLE" not in sql
    for table in ("engagement", "period", "party", "upload", "bill"):
        assert f"REVOKE UPDATE ON TABLE {table} FROM oak_receivables_app" in sql
    assert "GRANT UPDATE (created_at) ON TABLE engagement TO oak_receivables_app" in sql


def test_another_modules_database_is_refused() -> None:
    url = "postgresql+psycopg://user:x@localhost:5432/oak_binder"

    with pytest.raises(ValueError, match="never connects"):
        command.upgrade(alembic_config(url, io.StringIO()), "head", sql=True)


def test_a_missing_url_stops_with_a_clear_message() -> None:
    with pytest.raises(SystemExit, match="Nothing was changed"):
        command.upgrade(alembic_config(None, io.StringIO()), "head", sql=True)
