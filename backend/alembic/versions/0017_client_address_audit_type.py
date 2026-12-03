"""The client's address and the type of audit, given when an engagement is created.

Revision ID: 0017
Revises: 0016
Create Date: 2026-12-03

Adds two columns to the engagement table that may be empty (engagements created earlier have
neither). No saved row is changed.
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0017"
down_revision: str | None = "0016"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

AUDIT_TYPES = "'statutory', 'tax', 'internal', 'stock', 'bank', 'other'"


def upgrade() -> None:
    op.add_column("engagement", sa.Column("client_address", sa.Text(), nullable=True))
    op.add_column("engagement", sa.Column("audit_type", sa.Text(), nullable=True))
    op.create_check_constraint(
        op.f("ck_engagement_client_address_valid"),
        "engagement",
        "client_address IS NULL OR (btrim(client_address) <> '' "
        "AND char_length(client_address) <= 500)",
    )
    op.create_check_constraint(
        op.f("ck_engagement_audit_type_valid"), "engagement", f"audit_type IN ({AUDIT_TYPES})"
    )


def downgrade() -> None:
    op.drop_constraint(op.f("ck_engagement_audit_type_valid"), "engagement", type_="check")
    op.drop_constraint(op.f("ck_engagement_client_address_valid"), "engagement", type_="check")
    op.drop_column("engagement", "audit_type")
    op.drop_column("engagement", "client_address")
