"""What each bill is for: a nature (goods, services or not trade) and a description.

Revision ID: 0016
Revises: 0015
Create Date: 2026-12-03

Adds two columns to the bill table that may be empty (bills saved earlier have neither), and
allows a response to the new bill flag E11 (not a trade receivable). No saved row is changed.
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0016"
down_revision: str | None = "0015"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

CODES_BEFORE = "code ~ '^E0[1-8]$'"
CODES_AFTER = "code ~ '^E(0[1-8]|11)$'"


def _replace(table: str, name: str, rule: str) -> None:
    op.drop_constraint(op.f(f"ck_{table}_{name}"), table, type_="check")
    op.create_check_constraint(op.f(f"ck_{table}_{name}"), table, rule)


def upgrade() -> None:
    op.add_column("bill", sa.Column("nature", sa.Text(), nullable=True))
    op.add_column("bill", sa.Column("description", sa.Text(), nullable=True))
    op.create_check_constraint(
        op.f("ck_bill_nature_valid"), "bill", "nature IN ('goods', 'services', 'not_trade')"
    )
    op.create_check_constraint(
        op.f("ck_bill_description_valid"),
        "bill",
        "description IS NULL OR (btrim(description) <> '' AND char_length(description) <= 500)",
    )
    _replace("exception_response", "code_valid", CODES_AFTER)


def downgrade() -> None:
    _replace("exception_response", "code_valid", CODES_BEFORE)
    op.drop_constraint(op.f("ck_bill_description_valid"), "bill", type_="check")
    op.drop_constraint(op.f("ck_bill_nature_valid"), "bill", type_="check")
    op.drop_column("bill", "description")
    op.drop_column("bill", "nature")
