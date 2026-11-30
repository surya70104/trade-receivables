"""Saved responses to exception flags. Rows are only ever added.

Revision ID: 0004
Revises: 0003
Create Date: 2026-11-30
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0004"
down_revision: str | None = "0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "exception_response",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("bill_id", sa.Uuid(), nullable=False),
        sa.Column("code", sa.Text(), nullable=False),
        sa.Column("status", sa.Text(), nullable=False),
        sa.Column("note", sa.Text(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("clock_timestamp()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_exception_response")),
        sa.ForeignKeyConstraint(
            ["bill_id"], ["bill.id"], name=op.f("fk_exception_response_bill"), ondelete="RESTRICT"
        ),
        sa.CheckConstraint("code ~ '^E0[1-8]$'", name=op.f("ck_exception_response_code_valid")),
        sa.CheckConstraint(
            "status IN ('follow_up', 'reviewed')",
            name=op.f("ck_exception_response_status_valid"),
        ),
        sa.CheckConstraint(
            "btrim(note) <> '' AND char_length(note) <= 2000",
            name=op.f("ck_exception_response_note_valid"),
        ),
    )
    op.create_index(op.f("ix_exception_response_bill_id"), "exception_response", ["bill_id"])
    # The app may add and read responses. It may not change or delete them, so history stays.
    op.execute("GRANT SELECT, INSERT ON TABLE exception_response TO oak_receivables_app")


def downgrade() -> None:
    op.drop_table("exception_response")
