"""The date of a test, the evidence examined, and why and how a customer was chosen.

Revision ID: 0009
Revises: 0008
Create Date: 2026-12-01

Adds two columns that may be empty, and one table. No saved row is changed; earlier card
versions show "not recorded".
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0009"
down_revision: str | None = "0008"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TABLE = "confirmation_selection"


def upgrade() -> None:
    op.add_column("procedure_version", sa.Column("test_date", sa.Date(), nullable=True))
    op.add_column("procedure_version", sa.Column("evidence_examined", sa.Text(), nullable=True))
    op.create_check_constraint(
        op.f("ck_procedure_version_evidence_examined_valid"),
        "procedure_version",
        "evidence_examined IS NULL OR "
        "(btrim(evidence_examined) <> '' AND char_length(evidence_examined) <= 5000)",
    )
    op.create_table(
        TABLE,
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("confirmation_id", sa.Uuid(), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("method", sa.Text(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("clock_timestamp()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name=op.f(f"pk_{TABLE}")),
        sa.ForeignKeyConstraint(
            ["confirmation_id"],
            ["confirmation.id"],
            name=op.f(f"fk_{TABLE}_confirmation"),
            ondelete="RESTRICT",
        ),
        # Recorded once for each confirmation.
        sa.UniqueConstraint("confirmation_id", name=op.f(f"uq_{TABLE}_confirmation_id")),
        sa.CheckConstraint(
            "btrim(reason) <> '' AND char_length(reason) <= 2000",
            name=op.f(f"ck_{TABLE}_reason_valid"),
        ),
        sa.CheckConstraint(
            "btrim(method) <> '' AND char_length(method) <= 200",
            name=op.f(f"ck_{TABLE}_method_valid"),
        ),
    )
    op.execute(f"GRANT SELECT, INSERT ON TABLE {TABLE} TO oak_receivables_app")


def downgrade() -> None:
    op.drop_table(TABLE)
    op.drop_constraint(
        op.f("ck_procedure_version_evidence_examined_valid"),
        "procedure_version",
        type_="check",
    )
    op.drop_column("procedure_version", "evidence_examined")
    op.drop_column("procedure_version", "test_date")
