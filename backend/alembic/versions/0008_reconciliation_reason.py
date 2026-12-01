"""Reasons recorded for a difference between the bills and the book balance.

Revision ID: 0008
Revises: 0007
Create Date: 2026-12-01

Adds one table. No saved row is changed.
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0008"
down_revision: str | None = "0007"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TABLE = "reconciliation_reason"


def _check(name: str, rule: str) -> sa.CheckConstraint:
    return sa.CheckConstraint(rule, name=op.f(f"ck_{TABLE}_{name}"))


def _money(column: str) -> sa.CheckConstraint:
    return _check(
        f"{column}_exact_money",
        f"abs({column}) < 10000000000000000 AND {column} = round({column}, 2)",
    )


def upgrade() -> None:
    op.create_table(
        TABLE,
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("period_id", sa.Uuid(), nullable=False),
        # The two amounts the reason explains. If either changes, it no longer applies.
        sa.Column("book_amount", sa.Numeric(), nullable=False),
        sa.Column("positive_bills", sa.Numeric(), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("recorded_by", sa.Text(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("clock_timestamp()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name=op.f(f"pk_{TABLE}")),
        sa.ForeignKeyConstraint(
            ["period_id"], ["period.id"], name=op.f(f"fk_{TABLE}_period"), ondelete="RESTRICT"
        ),
        _money("book_amount"),
        _money("positive_bills"),
        _check("has_difference", "book_amount <> positive_bills"),
        _check("reason_valid", "btrim(reason) <> '' AND char_length(reason) <= 2000"),
        _check(
            "recorded_by_valid",
            "btrim(recorded_by) <> '' AND char_length(recorded_by) <= 100",
        ),
    )
    op.create_index(op.f(f"ix_{TABLE}_period_id"), TABLE, ["period_id"])
    # The app may add and read these. It may not change or delete them, so history stays.
    op.execute(f"GRANT SELECT, INSERT ON TABLE {TABLE} TO oak_receivables_app")


def downgrade() -> None:
    op.drop_table(TABLE)
