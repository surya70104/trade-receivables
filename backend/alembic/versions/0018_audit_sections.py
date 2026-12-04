"""Planning and completion sections: acceptance, engagement letter, understanding the entity,
materiality, risks and response, receipts after the year-end and management representation.

Revision ID: 0018
Revises: 0017
Create Date: 2026-12-04

Adds one table the app can only add to and read. No saved row is changed.
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0018"
down_revision: str | None = "0017"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

SECTIONS = (
    "'acceptance', 'engagement_letter', 'understanding', 'materiality', 'risk_response', "
    "'subsequent_receipts', 'representation'"
)
TABLE = "audit_section_record"


def _check(name: str, rule: str) -> sa.CheckConstraint:
    return sa.CheckConstraint(rule, name=op.f(f"ck_{TABLE}_{name}"))


def upgrade() -> None:
    op.create_table(
        TABLE,
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("engagement_id", sa.Uuid(), nullable=False),
        sa.Column("section", sa.Text(), nullable=False),
        sa.Column("status", sa.Text(), nullable=False),
        sa.Column("answers", postgresql.JSONB(), nullable=False),
        sa.Column("recorded_by", sa.Text(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("clock_timestamp()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name=op.f(f"pk_{TABLE}")),
        sa.ForeignKeyConstraint(
            ["engagement_id"],
            ["engagement.id"],
            name=op.f(f"fk_{TABLE}_engagement"),
            ondelete="RESTRICT",
        ),
        _check("section_valid", f"section IN ({SECTIONS})"),
        _check("status_valid", "status IN ('in_progress', 'done')"),
        _check(
            "answers_valid",
            "jsonb_typeof(answers) = 'object' AND octet_length(answers::text) <= 200000",
        ),
        _check(
            "recorded_by_valid",
            "btrim(recorded_by) <> '' AND char_length(recorded_by) <= 100",
        ),
    )
    op.create_index(
        "ix_audit_section_record_engagement_section", TABLE, ["engagement_id", "section"]
    )
    # The app may add and read these. It may not change or delete them, so history stays.
    op.execute(f"GRANT SELECT, INSERT ON TABLE {TABLE} TO oak_receivables_app")


def downgrade() -> None:
    op.drop_table(TABLE)
