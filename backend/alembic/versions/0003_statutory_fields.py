"""Fields the Schedule III ageing needs. All may be empty, which means "not given".

Revision ID: 0003
Revises: 0002
Create Date: 2026-11-30
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0003"
down_revision: str | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

BILL_COLUMNS: tuple[tuple[str, sa.types.TypeEngine[object]], ...] = (
    ("due_date", sa.Date()),
    ("no_due_date_agreed", sa.Boolean()),
    ("transaction_date", sa.Date()),
    ("current_status", sa.Text()),
    ("unbilled", sa.Boolean()),
    ("disputed", sa.Boolean()),
    ("credit_quality", sa.Text()),
    ("secured", sa.Boolean()),
)


def upgrade() -> None:
    for name, kind in BILL_COLUMNS:
        op.add_column("bill", sa.Column(name, kind, nullable=True))
    op.create_check_constraint(
        op.f("ck_bill_current_status_valid"),
        "bill",
        "current_status IN ('current', 'non_current')",
    )
    op.create_check_constraint(
        op.f("ck_bill_credit_quality_valid"),
        "bill",
        "credit_quality IN ('good', 'significant_increase', 'impaired')",
    )
    op.add_column("party", sa.Column("classification", sa.Text(), nullable=True))
    op.add_column("party", sa.Column("director_related", sa.Boolean(), nullable=True))
    op.create_check_constraint(
        op.f("ck_party_classification_not_blank"), "party", "btrim(classification) <> ''"
    )


def downgrade() -> None:
    op.drop_constraint(op.f("ck_party_classification_not_blank"), "party", type_="check")
    op.drop_column("party", "director_related")
    op.drop_column("party", "classification")
    op.drop_constraint(op.f("ck_bill_credit_quality_valid"), "bill", type_="check")
    op.drop_constraint(op.f("ck_bill_current_status_valid"), "bill", type_="check")
    for name, _ in reversed(BILL_COLUMNS):
        op.drop_column("bill", name)
