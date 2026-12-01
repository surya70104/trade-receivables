"""The accounting framework and the report date, typed for section 1 of the paper.

Revision ID: 0011
Revises: 0010
Create Date: 2026-12-01

Widens the kinds of saved paper text. No saved row is changed.
"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

revision: str = "0011"
down_revision: str | None = "0010"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TABLE = "paper_text"
NAME = "ck_paper_text_kind_valid"


def _kinds(kinds: str) -> None:
    op.drop_constraint(op.f(NAME), TABLE, type_="check")
    op.create_check_constraint(op.f(NAME), TABLE, f"kind IN ({kinds})")


def upgrade() -> None:
    _kinds("'scope', 'conclusion', 'accounting_framework', 'report_date'")


def downgrade() -> None:
    # Fails, changing nothing, if either new kind has been saved.
    _kinds("'scope', 'conclusion'")
