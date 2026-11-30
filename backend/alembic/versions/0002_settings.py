"""Engagement settings: operational day limits and book-balance tolerance.

Revision ID: 0002
Revises: 0001
Create Date: 2026-11-30
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import ARRAY

revision: str = "0002"
down_revision: str | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "engagement_setting",
        sa.Column("engagement_id", sa.Uuid(), nullable=False),
        sa.Column("operational_day_limits", ARRAY(sa.Integer()), nullable=True),
        sa.Column("book_tolerance", sa.Numeric(), nullable=True),
        sa.PrimaryKeyConstraint("engagement_id", name=op.f("pk_engagement_setting")),
        sa.ForeignKeyConstraint(
            ["engagement_id"],
            ["engagement.id"],
            name=op.f("fk_engagement_setting_engagement"),
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            "abs(book_tolerance) < 10000000000000000 AND book_tolerance = round(book_tolerance, 2)",
            name=op.f("ck_engagement_setting_book_tolerance_exact_money"),
        ),
        sa.CheckConstraint(
            "book_tolerance >= 0",
            name=op.f("ck_engagement_setting_book_tolerance_not_negative"),
        ),
    )
    op.execute("GRANT SELECT, INSERT, UPDATE ON TABLE engagement_setting TO oak_receivables_app")


def downgrade() -> None:
    op.drop_table("engagement_setting")
