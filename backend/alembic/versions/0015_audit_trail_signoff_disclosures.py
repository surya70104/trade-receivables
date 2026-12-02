"""Names on every action, more sign-off steps, and the receivables disclosure records.

Revision ID: 0015
Revises: 0014
Create Date: 2026-12-02

Adds columns that may be empty (rows saved earlier have no name), widens two lists of allowed
values, and adds two tables the app can only add to and read. No saved row is changed.
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0015"
down_revision: str | None = "0014"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

NAMED = (
    "book_balance_change",
    "setting_change",
    "confirmation_entry",
    "confirmation_selection",
    "exception_response",
)
TEXT_KINDS_BEFORE = (
    "'scope', 'conclusion', 'accounting_framework', 'report_date', 'significant_matters', "
    "'discussions', 'inconsistencies'"
)
TEXT_KINDS_AFTER = TEXT_KINDS_BEFORE + (
    ", 'materiality', 'performance_materiality', 'risk_assessment', 'sa705_impact'"
)
CATEGORIES = (
    "'holding', 'subsidiary', 'associate', 'joint_venture', 'key_management_personnel', 'other'"
)


def _check(table: str, name: str, rule: str) -> sa.CheckConstraint:
    return sa.CheckConstraint(rule, name=op.f(f"ck_{table}_{name}"))


def _replace(table: str, name: str, rule: str) -> None:
    op.drop_constraint(op.f(f"ck_{table}_{name}"), table, type_="check")
    op.create_check_constraint(op.f(f"ck_{table}_{name}"), table, rule)


def _history_columns(table: str, owner: str, target: str) -> list[sa.schema.SchemaItem]:
    return [
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column(owner, sa.Uuid(), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f(f"pk_{table}")),
        sa.ForeignKeyConstraint(
            [owner], [f"{target}.id"], name=op.f(f"fk_{table}_{target}"), ondelete="RESTRICT"
        ),
    ]


def upgrade() -> None:
    for table in NAMED:
        op.add_column(table, sa.Column("recorded_by", sa.Text(), nullable=True))
        op.create_check_constraint(
            op.f(f"ck_{table}_recorded_by_valid"),
            table,
            "recorded_by IS NULL OR (btrim(recorded_by) <> '' AND char_length(recorded_by) <= 100)",
        )

    _replace("paper_text", "kind_valid", f"kind IN ({TEXT_KINDS_AFTER})")
    _replace(
        "paper_signature",
        "action_valid",
        "action IN ('prepared', 'approved', 'returned', 'quality_approved', "
        "'quality_returned', 'unlocked')",
    )
    # A row that acts on an earlier signature (a review, a quality review, an unlock) points at
    # it through prepared_id. Returning, and unlocking, need a reason.
    _replace(
        "paper_signature",
        "returned_has_note",
        "action NOT IN ('returned', 'quality_returned', 'unlocked') OR btrim(note) <> ''",
    )

    op.create_table(
        "loss_allowance",
        *_history_columns("loss_allowance", "period_id", "period"),
        # As entered from management's own working. The app calculates nothing.
        sa.Column("amount", sa.Numeric(), nullable=False),
        sa.Column("basis", sa.Text(), nullable=False),
        sa.Column("recorded_by", sa.Text(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("clock_timestamp()"),
            nullable=False,
        ),
        _check(
            "loss_allowance",
            "amount_valid",
            "amount >= 0 AND amount < 10000000000000000 AND amount = round(amount, 2)",
        ),
        _check(
            "loss_allowance", "basis_valid", "btrim(basis) <> '' AND char_length(basis) <= 2000"
        ),
        _check(
            "loss_allowance",
            "recorded_by_valid",
            "btrim(recorded_by) <> '' AND char_length(recorded_by) <= 100",
        ),
    )
    op.create_index(op.f("ix_loss_allowance_period_id"), "loss_allowance", ["period_id"])

    op.create_table(
        "party_disclosure",
        *_history_columns("party_disclosure", "engagement_id", "engagement"),
        sa.Column("party_code", sa.Text(), nullable=False),
        sa.Column("related_party", sa.Boolean(), nullable=False),
        sa.Column("related_category", sa.Text(), nullable=True),
        # Debts due by a director or officer, or by a firm or private company in which a
        # director is interested (Schedule III Division II).
        sa.Column("director_interest", sa.Boolean(), nullable=False),
        sa.Column("note", sa.Text(), nullable=False),
        sa.Column("recorded_by", sa.Text(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("clock_timestamp()"),
            nullable=False,
        ),
        _check(
            "party_disclosure",
            "party_code_valid",
            "btrim(party_code) <> '' AND char_length(party_code) <= 100",
        ),
        _check(
            "party_disclosure",
            "category_valid",
            f"(related_party AND related_category IN ({CATEGORIES})) "
            "OR (NOT related_party AND related_category IS NULL)",
        ),
        _check("party_disclosure", "note_length", "char_length(note) <= 2000"),
        _check(
            "party_disclosure",
            "recorded_by_valid",
            "btrim(recorded_by) <> '' AND char_length(recorded_by) <= 100",
        ),
    )
    op.create_index(
        op.f("ix_party_disclosure_engagement_id"), "party_disclosure", ["engagement_id"]
    )
    # The app may add and read these. It may not change or delete them, so history stays.
    for table in ("loss_allowance", "party_disclosure"):
        op.execute(f"GRANT SELECT, INSERT ON TABLE {table} TO oak_receivables_app")


def downgrade() -> None:
    op.drop_table("party_disclosure")
    op.drop_table("loss_allowance")
    # Each of these fails, changing nothing, if a newer value has been saved.
    _replace("paper_signature", "returned_has_note", "action <> 'returned' OR btrim(note) <> ''")
    _replace("paper_signature", "action_valid", "action IN ('prepared', 'approved', 'returned')")
    _replace("paper_text", "kind_valid", f"kind IN ({TEXT_KINDS_BEFORE})")
    for table in reversed(NAMED):
        op.drop_constraint(op.f(f"ck_{table}_recorded_by_valid"), table, type_="check")
        op.drop_column(table, "recorded_by")
