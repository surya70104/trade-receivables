"""Negative confirmation requests (SA 505 paragraph 15) and undelivered requests.

Revision ID: 0010
Revises: 0009
Create Date: 2026-12-01

Adds columns that may be empty and widens the list of steps. No saved row is changed.
Requests saved earlier have no type and are read as positive, the only type that existed.
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0010"
down_revision: str | None = "0009"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TABLE = "confirmation_entry"
# The four conditions of paragraph 15, (a) to (d).
CONDITIONS = (
    "low_risk_and_controls",
    "many_small_similar",
    "low_exception_rate",
    "no_reason_to_disregard",
)
OLD_ACTIONS = (
    "'sent', 'follow_up', 'reply', 'reliability', 'no_reply', 'investigated', "
    "'alternative', 'refused', 'withdrawn'"
)


def _action_rule(actions: str) -> None:
    name = op.f(f"ck_{TABLE}_action_valid")
    op.drop_constraint(name, TABLE, type_="check")
    op.create_check_constraint(name, TABLE, f"action IN ({actions})")


def upgrade() -> None:
    op.add_column(TABLE, sa.Column("request_type", sa.Text(), nullable=True))
    for column in ("only_substantive", *CONDITIONS):
        op.add_column(TABLE, sa.Column(column, sa.Boolean(), nullable=True))
    _action_rule(OLD_ACTIONS + ", 'undelivered'")
    op.create_check_constraint(
        op.f(f"ck_{TABLE}_request_type_valid"),
        TABLE,
        "request_type IS NULL OR (action = 'sent' AND request_type IN ('positive', 'negative'))",
    )
    none = " AND ".join(f"{c} IS NULL" for c in CONDITIONS)
    all_true = " AND ".join(f"{c} IS TRUE" for c in CONDITIONS)
    # A negative request says whether it is the only substantive procedure; if it is, all four
    # conditions must hold. No other entry carries any of these answers.
    op.create_check_constraint(
        op.f(f"ck_{TABLE}_negative_conditions"),
        TABLE,
        "CASE WHEN request_type = 'negative' THEN "
        f"(only_substantive IS FALSE AND {none}) OR "
        f"(only_substantive IS TRUE AND {all_true}) "
        f"ELSE only_substantive IS NULL AND {none} END",
    )
    # Paragraph 13 is about positive replies.
    op.create_check_constraint(
        op.f(f"ck_{TABLE}_negative_needs_no_reply"),
        TABLE,
        "request_type IS DISTINCT FROM 'negative' OR reply_necessary IS FALSE",
    )


def downgrade() -> None:
    for name in ("negative_needs_no_reply", "negative_conditions", "request_type_valid"):
        op.drop_constraint(op.f(f"ck_{TABLE}_{name}"), TABLE, type_="check")
    _action_rule(OLD_ACTIONS)
    for column in (*reversed(CONDITIONS), "only_substantive", "request_type"):
        op.drop_column(TABLE, column)
