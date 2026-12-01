"""The standard each recorded test follows.

Revision ID: 0014
Revises: 0013
Create Date: 2026-12-02

Adds one column that may be empty: versions saved earlier have none. No saved row is changed.
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0014"
down_revision: str | None = "0013"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

NAME = "ck_procedure_version_standard_valid"


def upgrade() -> None:
    op.add_column("procedure_version", sa.Column("standard", sa.Text(), nullable=True))
    op.create_check_constraint(
        op.f(NAME),
        "procedure_version",
        "standard IS NULL OR (btrim(standard) <> '' AND char_length(standard) <= 200)",
    )


def downgrade() -> None:
    op.drop_constraint(op.f(NAME), "procedure_version", type_="check")
    op.drop_column("procedure_version", "standard")
