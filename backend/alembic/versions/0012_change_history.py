"""History of book balances and settings.

Revision ID: 0012
Revises: 0011
Create Date: 2026-12-01

Adds two tables. No saved row is changed or copied: a value saved earlier is copied into the
history by the app the first time it is changed.
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0012"
down_revision: str | None = "0011"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _check(table: str, name: str, rule: str) -> sa.CheckConstraint:
    return sa.CheckConstraint(rule, name=op.f(f"ck_{table}_{name}"))


def _money(table: str, column: str) -> sa.CheckConstraint:
    return _check(
        table,
        f"{column}_exact_money",
        f"abs({column}) < 10000000000000000 AND {column} = round({column}, 2)",
    )


def _history_table(table: str, owner: str, target: str, *parts: sa.schema.SchemaItem) -> None:
    op.create_table(
        table,
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column(owner, sa.Uuid(), nullable=False),
        *parts,
        # True for a value that was already saved before history began: its time is unknown.
        sa.Column("saved_before_history", sa.Boolean(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("clock_timestamp()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name=op.f(f"pk_{table}")),
        sa.ForeignKeyConstraint(
            [owner], [f"{target}.id"], name=op.f(f"fk_{table}_{target}"), ondelete="RESTRICT"
        ),
    )
    op.create_index(op.f(f"ix_{table}_{owner}"), table, [owner])
    # The app may add and read these. It may not change or delete them, so history stays.
    op.execute(f"GRANT SELECT, INSERT ON TABLE {table} TO oak_receivables_app")


def upgrade() -> None:
    _history_table(
        "book_balance_change",
        "period_id",
        "period",
        sa.Column("amount", sa.Numeric(), nullable=False),
        _money("book_balance_change", "amount"),
    )
    _history_table(
        "setting_change",
        "engagement_id",
        "engagement",
        # Empty means the standard was in use.
        sa.Column("operational_day_limits", postgresql.ARRAY(sa.Integer())),
        sa.Column("book_tolerance", sa.Numeric()),
        _money("setting_change", "book_tolerance"),
        _check("setting_change", "book_tolerance_not_negative", "book_tolerance >= 0"),
    )


def downgrade() -> None:
    op.drop_table("setting_change")
    op.drop_table("book_balance_change")
