from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    ForeignKey,
    ForeignKeyConstraint,
    Numeric,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column

from oak_receivables.db import Base
from oak_receivables.models.common import exact_money, id_column, not_blank


class Bill(Base):
    """One unpaid bill or balance, as uploaded.

    * ``party_code`` is always kept as uploaded. ``party_id`` is empty when it matches no
      customer, so such a bill is saved and can be reported (requirement L-08), not lost.
      When ``party_id`` is set, it must be a customer of the same engagement with that code.
    * ``bill_date`` may be empty: undated bills must be reported (requirement L-07).
    * Bill numbers are not unique, so duplicates can be reported instead of rejected.
    * The Schedule III fields may all be empty, meaning "not given". Empty is never read as
      "no" or "good".
    """

    __tablename__ = "bill"
    __table_args__ = (
        ForeignKeyConstraint(
            ["engagement_id", "period_id"],
            ["period.engagement_id", "period.id"],
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["engagement_id", "party_id", "party_code"],
            ["party.engagement_id", "party.id", "party.code"],
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["engagement_id", "upload_id"],
            ["upload.engagement_id", "upload.id"],
            ondelete="RESTRICT",
        ),
        not_blank("party_code"),
        CheckConstraint(
            "current_status IN ('current', 'non_current')", name="current_status_valid"
        ),
        CheckConstraint(
            "credit_quality IN ('good', 'significant_increase', 'impaired')",
            name="credit_quality_valid",
        ),
        exact_money("amount"),
        CheckConstraint("nature IN ('goods', 'services', 'not_trade')", name="nature_valid"),
        CheckConstraint(
            "description IS NULL OR (btrim(description) <> '' AND char_length(description) <= 500)",
            name="description_valid",
        ),
    )

    id: Mapped[uuid.UUID] = id_column()
    engagement_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)
    period_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False, index=True)
    upload_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)
    party_code: Mapped[str] = mapped_column(Text, nullable=False)
    party_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    ledger: Mapped[str | None] = mapped_column(Text)
    bill_number: Mapped[str | None] = mapped_column(Text)
    bill_date: Mapped[date | None] = mapped_column(Date)
    amount: Mapped[Decimal] = mapped_column(Numeric, nullable=False)
    due_date: Mapped[date | None] = mapped_column(Date)
    no_due_date_agreed: Mapped[bool | None] = mapped_column(Boolean)
    transaction_date: Mapped[date | None] = mapped_column(Date)
    current_status: Mapped[str | None] = mapped_column(Text)
    unbilled: Mapped[bool | None] = mapped_column(Boolean)
    disputed: Mapped[bool | None] = mapped_column(Boolean)
    credit_quality: Mapped[str | None] = mapped_column(Text)
    secured: Mapped[bool | None] = mapped_column(Boolean)
    # What the bill is for: goods, services or not_trade. Empty means not given.
    nature: Mapped[str | None] = mapped_column(Text)
    description: Mapped[str | None] = mapped_column(Text)


class BookBalance(Base):
    """The trade receivables balance per the accounts for one period. Exactly which balance
    the checks compare it with is open (proposal P-06)."""

    __tablename__ = "book_balance"
    __table_args__ = (UniqueConstraint("period_id"), exact_money("amount"))

    id: Mapped[uuid.UUID] = id_column()
    period_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("period.id", ondelete="RESTRICT"), nullable=False
    )
    amount: Mapped[Decimal] = mapped_column(Numeric, nullable=False)
