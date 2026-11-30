"""Storage tables: engagement, period, party, upload, bill, book_balance.

Revision ID: 0001
Revises:
Create Date: 2026-11-30
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0001"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

APP_ROLE = "oak_receivables_app"
TABLES = ("engagement", "period", "party", "upload", "bill", "book_balance")


def _id() -> sa.Column[object]:
    return sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False)


def _created(name: str) -> sa.Column[object]:
    return sa.Column(name, sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False)


def _not_blank(table: str, column: str) -> sa.CheckConstraint:
    return sa.CheckConstraint(f"btrim({column}) <> ''", name=op.f(f"ck_{table}_{column}_not_blank"))


def _exact_money(table: str, column: str) -> sa.CheckConstraint:
    return sa.CheckConstraint(
        f"abs({column}) < 10000000000000000 AND {column} = round({column}, 2)",
        name=op.f(f"ck_{table}_{column}_exact_money"),
    )


def _engagement_fk(table: str) -> sa.ForeignKeyConstraint:
    return sa.ForeignKeyConstraint(
        ["engagement_id"],
        ["engagement.id"],
        name=op.f(f"fk_{table}_engagement"),
        ondelete="RESTRICT",
    )


def upgrade() -> None:
    op.create_table(
        "engagement",
        _id(),
        sa.Column("reference", sa.Text(), nullable=False),
        sa.Column("client_name", sa.Text(), nullable=False),
        _created("created_at"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_engagement")),
        sa.UniqueConstraint("reference", name=op.f("uq_engagement_reference")),
        _not_blank("engagement", "reference"),
        _not_blank("engagement", "client_name"),
    )
    op.create_table(
        "period",
        _id(),
        sa.Column("engagement_id", sa.Uuid(), nullable=False),
        sa.Column("kind", sa.Text(), nullable=False),
        sa.Column("reporting_date", sa.Date(), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_period")),
        sa.UniqueConstraint("engagement_id", "kind", name=op.f("uq_period_engagement_id_kind")),
        sa.UniqueConstraint("engagement_id", "id", name=op.f("uq_period_engagement_id_id")),
        sa.CheckConstraint("kind IN ('current', 'prior')", name=op.f("ck_period_kind_valid")),
        _engagement_fk("period"),
    )
    op.create_table(
        "party",
        _id(),
        sa.Column("engagement_id", sa.Uuid(), nullable=False),
        sa.Column("code", sa.Text(), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_party")),
        sa.UniqueConstraint("engagement_id", "code", name=op.f("uq_party_engagement_id_code")),
        sa.UniqueConstraint(
            "engagement_id", "id", "code", name=op.f("uq_party_engagement_id_id_code")
        ),
        _not_blank("party", "code"),
        _not_blank("party", "name"),
        _engagement_fk("party"),
    )
    op.create_table(
        "upload",
        _id(),
        sa.Column("engagement_id", sa.Uuid(), nullable=False),
        sa.Column("file_name", sa.Text(), nullable=False),
        _created("uploaded_at"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_upload")),
        sa.UniqueConstraint("engagement_id", "id", name=op.f("uq_upload_engagement_id_id")),
        _not_blank("upload", "file_name"),
        _engagement_fk("upload"),
    )
    op.create_table(
        "bill",
        _id(),
        sa.Column("engagement_id", sa.Uuid(), nullable=False),
        sa.Column("period_id", sa.Uuid(), nullable=False),
        sa.Column("upload_id", sa.Uuid(), nullable=False),
        sa.Column("party_code", sa.Text(), nullable=False),
        sa.Column("party_id", sa.Uuid(), nullable=True),
        sa.Column("ledger", sa.Text(), nullable=True),
        sa.Column("bill_number", sa.Text(), nullable=True),
        sa.Column("bill_date", sa.Date(), nullable=True),
        sa.Column("amount", sa.Numeric(), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_bill")),
        sa.ForeignKeyConstraint(
            ["engagement_id", "period_id"],
            ["period.engagement_id", "period.id"],
            name=op.f("fk_bill_period"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["engagement_id", "party_id", "party_code"],
            ["party.engagement_id", "party.id", "party.code"],
            name=op.f("fk_bill_party"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["engagement_id", "upload_id"],
            ["upload.engagement_id", "upload.id"],
            name=op.f("fk_bill_upload"),
            ondelete="RESTRICT",
        ),
        _not_blank("bill", "party_code"),
        _exact_money("bill", "amount"),
    )
    op.create_index(op.f("ix_bill_period_id"), "bill", ["period_id"])
    op.create_table(
        "book_balance",
        _id(),
        sa.Column("period_id", sa.Uuid(), nullable=False),
        sa.Column("amount", sa.Numeric(), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_book_balance")),
        sa.UniqueConstraint("period_id", name=op.f("uq_book_balance_period_id")),
        sa.ForeignKeyConstraint(
            ["period_id"],
            ["period.id"],
            name=op.f("fk_book_balance_period"),
            ondelete="RESTRICT",
        ),
        _exact_money("book_balance", "amount"),
    )
    # The running app may read, add and change rows. It may not delete them (no feature needs
    # that yet) or change any table's structure.
    for table in TABLES:
        op.execute(f"GRANT SELECT, INSERT, UPDATE ON TABLE {table} TO {APP_ROLE}")


def downgrade() -> None:
    for table in reversed(TABLES):
        op.drop_table(table)
