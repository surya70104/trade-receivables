"""Records for review: significant matters, discussions, inconsistent information, and what the
reviewer reviewed.

Revision ID: 0013
Revises: 0012
Create Date: 2026-12-01

Widens the kinds of saved paper text and adds one column that may be empty. No saved row is
changed.
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0013"
down_revision: str | None = "0012"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

KINDS = "ck_paper_text_kind_valid"
EARLIER = "'scope', 'conclusion', 'accounting_framework', 'report_date'"
ADDED = "'significant_matters', 'discussions', 'inconsistencies'"


def _kinds(kinds: str) -> None:
    op.drop_constraint(op.f(KINDS), "paper_text", type_="check")
    op.create_check_constraint(op.f(KINDS), "paper_text", f"kind IN ({kinds})")


def upgrade() -> None:
    _kinds(f"{EARLIER}, {ADDED}")
    op.add_column("paper_signature", sa.Column("reviewed", sa.Text(), nullable=True))
    # Only a review says what was reviewed.
    op.create_check_constraint(
        op.f("ck_paper_signature_reviewed_valid"),
        "paper_signature",
        "reviewed IS NULL OR (action <> 'prepared' AND btrim(reviewed) <> '' "
        "AND char_length(reviewed) <= 2000)",
    )


def downgrade() -> None:
    op.drop_constraint(op.f("ck_paper_signature_reviewed_valid"), "paper_signature", type_="check")
    op.drop_column("paper_signature", "reviewed")
    # Fails, changing nothing, if one of the added kinds has been saved.
    _kinds(EARLIER)
