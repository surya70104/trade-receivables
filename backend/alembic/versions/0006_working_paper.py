"""Procedure cards, evidence files, paper text and sign-off. Rows are only ever added.

Revision ID: 0006
Revises: 0005
Create Date: 2026-12-01
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0006"
down_revision: str | None = "0005"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TABLES = (
    "procedure_card",
    "procedure_version",
    "evidence_file",
    "paper_text",
    "paper_signature",
)


def _number() -> sa.Column[int]:
    return sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False)


def _uuid() -> sa.Column[sa.Uuid]:
    return sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False)


def _created() -> sa.Column[sa.DateTime]:
    return sa.Column(
        "created_at",
        sa.DateTime(timezone=True),
        server_default=sa.text("clock_timestamp()"),
        nullable=False,
    )


def _reference(table: str, column: str, target: str, name: str) -> sa.ForeignKeyConstraint:
    return sa.ForeignKeyConstraint(
        [column], [f"{target}.id"], name=op.f(f"fk_{table}_{name}"), ondelete="RESTRICT"
    )


def _check(table: str, name: str, rule: str) -> sa.CheckConstraint:
    return sa.CheckConstraint(rule, name=op.f(f"ck_{table}_{name}"))


def _text(table: str, column: str, longest: int) -> sa.CheckConstraint:
    return _check(
        table,
        f"{column}_valid",
        f"btrim({column}) <> '' AND char_length({column}) <= {longest}",
    )


def upgrade() -> None:
    op.create_table(
        "procedure_card",
        _uuid(),
        sa.Column("engagement_id", sa.Uuid(), nullable=False),
        sa.Column("number", sa.Integer(), nullable=False),
        _created(),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_procedure_card")),
        _reference("procedure_card", "engagement_id", "engagement", "engagement"),
        sa.UniqueConstraint(
            "engagement_id", "number", name=op.f("uq_procedure_card_engagement_id_number")
        ),
        _check("procedure_card", "number_positive", "number > 0"),
    )
    op.create_table(
        "procedure_version",
        _number(),
        sa.Column("card_id", sa.Uuid(), nullable=False),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("objective", sa.Text(), nullable=False),
        sa.Column("work_done", sa.Text(), nullable=False),
        sa.Column("finding", sa.Text(), nullable=False),
        sa.Column("outcome", sa.Text(), nullable=False),
        sa.Column("withdrawn", sa.Boolean(), nullable=False),
        sa.Column("done_by", sa.Text(), nullable=False),
        _created(),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_procedure_version")),
        _reference("procedure_version", "card_id", "procedure_card", "card"),
        _text("procedure_version", "title", 200),
        _text("procedure_version", "objective", 2000),
        _text("procedure_version", "work_done", 5000),
        _text("procedure_version", "done_by", 100),
        _check("procedure_version", "finding_length", "char_length(finding) <= 5000"),
        _check(
            "procedure_version",
            "outcome_valid",
            "outcome IN ('no_exception', 'exception', 'not_completed')",
        ),
        # An exception cannot be recorded without saying what was found.
        _check(
            "procedure_version",
            "exception_has_finding",
            "outcome <> 'exception' OR btrim(finding) <> ''",
        ),
    )
    op.create_index(op.f("ix_procedure_version_card_id"), "procedure_version", ["card_id"])
    op.create_table(
        "evidence_file",
        _uuid(),
        sa.Column("card_id", sa.Uuid(), nullable=False),
        sa.Column("file_name", sa.Text(), nullable=False),
        sa.Column("size", sa.Integer(), nullable=False),
        sa.Column("sha256", sa.Text(), nullable=False),
        sa.Column("content", sa.LargeBinary(), nullable=False),
        sa.Column("added_by", sa.Text(), nullable=False),
        _created(),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_evidence_file")),
        _reference("evidence_file", "card_id", "procedure_card", "card"),
        _text("evidence_file", "file_name", 200),
        _text("evidence_file", "added_by", 100),
        _check(
            "evidence_file",
            "size_matches",
            "size > 0 AND size <= 5242880 AND size = octet_length(content)",
        ),
        _check("evidence_file", "sha256_valid", "sha256 ~ '^[0-9a-f]{64}$'"),
    )
    op.create_index(op.f("ix_evidence_file_card_id"), "evidence_file", ["card_id"])
    op.create_table(
        "paper_text",
        _number(),
        sa.Column("engagement_id", sa.Uuid(), nullable=False),
        sa.Column("kind", sa.Text(), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("source", sa.Text(), nullable=False),
        # The AI model that answered. Empty for text the auditor saved.
        sa.Column("model", sa.Text(), nullable=True),
        sa.Column("saved_by", sa.Text(), nullable=False),
        _created(),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_paper_text")),
        _reference("paper_text", "engagement_id", "engagement", "engagement"),
        _check("paper_text", "kind_valid", "kind IN ('scope', 'conclusion')"),
        _check("paper_text", "source_valid", "source IN ('auditor', 'ai')"),
        _text("paper_text", "body", 20000),
        _text("paper_text", "saved_by", 100),
        _check("paper_text", "model_when_ai", "(source = 'ai') = (model IS NOT NULL)"),
        _check("paper_text", "ai_only_conclusion", "source <> 'ai' OR kind = 'conclusion'"),
    )
    op.create_index(op.f("ix_paper_text_engagement_id"), "paper_text", ["engagement_id"])
    op.create_table(
        "paper_signature",
        _number(),
        sa.Column("engagement_id", sa.Uuid(), nullable=False),
        sa.Column("action", sa.Text(), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("note", sa.Text(), nullable=False),
        sa.Column("content_hash", sa.Text(), nullable=False),
        # The whole paper as it was when the preparer signed it.
        sa.Column("snapshot", postgresql.JSONB(none_as_null=True), nullable=True),
        # For a review: the preparer's signature it reviews.
        sa.Column("prepared_id", sa.BigInteger(), nullable=True),
        _created(),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_paper_signature")),
        _reference("paper_signature", "engagement_id", "engagement", "engagement"),
        _reference("paper_signature", "prepared_id", "paper_signature", "prepared"),
        # One review for each signature by the preparer.
        sa.UniqueConstraint("prepared_id", name=op.f("uq_paper_signature_prepared_id")),
        _check("paper_signature", "action_valid", "action IN ('prepared', 'approved', 'returned')"),
        _text("paper_signature", "name", 100),
        _check("paper_signature", "note_length", "char_length(note) <= 2000"),
        _check(
            "paper_signature",
            "returned_has_note",
            "action <> 'returned' OR btrim(note) <> ''",
        ),
        _check("paper_signature", "hash_valid", "content_hash ~ '^[0-9a-f]{64}$'"),
        _check(
            "paper_signature",
            "shape_valid",
            "(action = 'prepared') = (snapshot IS NOT NULL) "
            "AND (action = 'prepared') = (prepared_id IS NULL)",
        ),
    )
    op.create_index(op.f("ix_paper_signature_engagement_id"), "paper_signature", ["engagement_id"])
    # The app may add and read these. It may not change or delete them, so history stays.
    for table in TABLES:
        op.execute(f"GRANT SELECT, INSERT ON TABLE {table} TO oak_receivables_app")


def downgrade() -> None:
    for table in reversed(TABLES):
        op.drop_table(table)
