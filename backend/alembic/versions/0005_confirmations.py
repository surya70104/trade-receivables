"""SA 505 confirmations and their entries. Rows are only ever added.

Revision ID: 0005
Revises: 0004
Create Date: 2026-11-30
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0005"
down_revision: str | None = "0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _created() -> sa.Column[sa.DateTime]:
    return sa.Column(
        "created_at",
        sa.DateTime(timezone=True),
        server_default=sa.text("clock_timestamp()"),
        nullable=False,
    )


def upgrade() -> None:
    op.create_table(
        "confirmation",
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("engagement_id", sa.Uuid(), nullable=False),
        sa.Column("period_id", sa.Uuid(), nullable=False),
        sa.Column("party_code", sa.Text(), nullable=False),
        sa.Column("book_amount", sa.Numeric(), nullable=False),
        _created(),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_confirmation")),
        sa.ForeignKeyConstraint(
            ["engagement_id", "period_id"],
            ["period.engagement_id", "period.id"],
            name=op.f("fk_confirmation_period"),
            ondelete="RESTRICT",
        ),
        sa.UniqueConstraint(
            "period_id", "party_code", name=op.f("uq_confirmation_period_id_party_code")
        ),
        sa.CheckConstraint(
            "btrim(party_code) <> ''", name=op.f("ck_confirmation_party_code_not_blank")
        ),
        sa.CheckConstraint(
            "abs(book_amount) < 10000000000000000 AND book_amount = round(book_amount, 2)",
            name=op.f("ck_confirmation_book_amount_exact_money"),
        ),
    )
    op.create_table(
        "confirmation_entry",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("confirmation_id", sa.Uuid(), nullable=False),
        sa.Column("action", sa.Text(), nullable=False),
        sa.Column("happened_on", sa.Date(), nullable=False),
        sa.Column("note", sa.Text(), nullable=False),
        sa.Column("outcome", sa.Text(), nullable=True),
        sa.Column("amount", sa.Numeric(), nullable=True),
        sa.Column("direct", sa.Boolean(), nullable=True),
        sa.Column("reply_necessary", sa.Boolean(), nullable=True),
        sa.Column("control_confirmed", sa.Boolean(), nullable=True),
        _created(),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_confirmation_entry")),
        sa.ForeignKeyConstraint(
            ["confirmation_id"],
            ["confirmation.id"],
            name=op.f("fk_confirmation_entry_confirmation"),
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            "action IN ('sent', 'follow_up', 'reply', 'reliability', 'no_reply', "
            "'investigated', 'alternative', 'refused', 'withdrawn')",
            name=op.f("ck_confirmation_entry_action_valid"),
        ),
        sa.CheckConstraint(
            "btrim(note) <> '' AND char_length(note) <= 2000",
            name=op.f("ck_confirmation_entry_note_valid"),
        ),
        # Each action has its own answers and no others. "IS TRUE" because a rule that
        # evaluates to unknown would otherwise be accepted.
        sa.CheckConstraint(
            "CASE action "
            "WHEN 'reliability' THEN (outcome IN ('reliable', 'unreliable')) IS TRUE "
            "WHEN 'investigated' THEN "
            "(outcome IN ('not_misstatement', 'misstatement')) IS TRUE "
            "WHEN 'alternative' THEN (outcome IN ('sufficient', 'not_sufficient')) IS TRUE "
            "WHEN 'refused' THEN (outcome IN ('reasonable', 'unreasonable')) IS TRUE "
            "ELSE outcome IS NULL END",
            name=op.f("ck_confirmation_entry_outcome_valid"),
        ),
        sa.CheckConstraint(
            "(action = 'reply') = (amount IS NOT NULL) "
            "AND (action = 'reply') = (direct IS NOT NULL)",
            name=op.f("ck_confirmation_entry_reply_complete"),
        ),
        sa.CheckConstraint(
            "amount IS NULL OR (abs(amount) < 10000000000000000 AND amount = round(amount, 2))",
            name=op.f("ck_confirmation_entry_amount_exact_money"),
        ),
        sa.CheckConstraint(
            "(action IN ('sent', 'refused')) = (reply_necessary IS NOT NULL)",
            name=op.f("ck_confirmation_entry_necessary_when_asked"),
        ),
        # A request is recorded as sent only with the auditor's control confirmed (para 7).
        sa.CheckConstraint(
            "CASE WHEN action IN ('sent', 'follow_up') THEN control_confirmed IS TRUE "
            "ELSE control_confirmed IS NULL END",
            name=op.f("ck_confirmation_entry_control_when_sent"),
        ),
    )
    op.create_index(
        op.f("ix_confirmation_entry_confirmation_id"), "confirmation_entry", ["confirmation_id"]
    )
    # The app may add and read these. It may not change or delete them, so history stays.
    op.execute("GRANT SELECT, INSERT ON TABLE confirmation TO oak_receivables_app")
    op.execute("GRANT SELECT, INSERT ON TABLE confirmation_entry TO oak_receivables_app")


def downgrade() -> None:
    op.drop_table("confirmation_entry")
    op.drop_table("confirmation")
