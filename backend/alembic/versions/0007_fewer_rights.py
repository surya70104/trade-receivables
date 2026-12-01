"""The app account may no longer change rows it never needs to change.

Revision ID: 0007
Revises: 0006
Create Date: 2026-12-01
"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

revision: str = "0007"
down_revision: str | None = "0006"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# Saved once by the app and never changed. Book balances and settings stay changeable.
UNCHANGING = ("engagement", "period", "party", "upload", "bill")


def upgrade() -> None:
    for table in UNCHANGING:
        op.execute(f"REVOKE UPDATE ON TABLE {table} FROM oak_receivables_app")
    # The app locks an engagement's row while it saves. PostgreSQL allows that only with the
    # right to change at least one column; the creation time is one no feature writes.
    op.execute("GRANT UPDATE (created_at) ON TABLE engagement TO oak_receivables_app")


def downgrade() -> None:
    op.execute("REVOKE UPDATE (created_at) ON TABLE engagement FROM oak_receivables_app")
    for table in UNCHANGING:
        op.execute(f"GRANT UPDATE ON TABLE {table} TO oak_receivables_app")
