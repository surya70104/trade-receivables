from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Identity,
    Numeric,
    Text,
    UniqueConstraint,
    Uuid,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from oak_receivables.db import Base
from oak_receivables.models.common import exact_money, id_column, not_blank


def _clock() -> Mapped[datetime]:
    return mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("clock_timestamp()")
    )


class Confirmation(Base):
    """One customer chosen for an SA 505 confirmation of the current year's balance.

    ``party_code`` is the same code the ageing uses, listed or not. ``book_amount`` is the
    customer's net total of saved bills when chosen: what the reply is compared with."""

    __tablename__ = "confirmation"
    __table_args__ = (
        ForeignKeyConstraint(
            ["engagement_id", "period_id"],
            ["period.engagement_id", "period.id"],
            ondelete="RESTRICT",
        ),
        UniqueConstraint("period_id", "party_code"),
        not_blank("party_code"),
        exact_money("book_amount"),
    )

    id: Mapped[uuid.UUID] = id_column()
    engagement_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)
    period_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)
    party_code: Mapped[str] = mapped_column(Text, nullable=False)
    book_amount: Mapped[Decimal] = mapped_column(Numeric, nullable=False)
    created_at: Mapped[datetime] = _clock()


class ConfirmationEntry(Base):
    """One thing that happened to a confirmation. The app can add and read rows only; a
    mistake is corrected by a later entry (decision DEC-27). The database rules that tie each
    action to its own fields are in migration 0005."""

    __tablename__ = "confirmation_entry"
    __table_args__ = (
        CheckConstraint(
            "action IN ('sent', 'follow_up', 'reply', 'reliability', 'no_reply', "
            "'investigated', 'alternative', 'refused', 'withdrawn', 'undelivered')",
            name="action_valid",
        ),
        CheckConstraint("btrim(note) <> '' AND char_length(note) <= 2000", name="note_valid"),
    )

    # A growing number: it orders entries even when two have the same time.
    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    confirmation_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("confirmation.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    action: Mapped[str] = mapped_column(Text, nullable=False)
    # The day it happened, as the auditor gives it. ``created_at`` is when it was recorded.
    happened_on: Mapped[date] = mapped_column(Date, nullable=False)
    note: Mapped[str] = mapped_column(Text, nullable=False)
    outcome: Mapped[str | None] = mapped_column(Text)
    amount: Mapped[Decimal | None] = mapped_column(Numeric)
    direct: Mapped[bool | None] = mapped_column(Boolean)
    reply_necessary: Mapped[bool | None] = mapped_column(Boolean)
    control_confirmed: Mapped[bool | None] = mapped_column(Boolean)
    # On a sent request. Empty on requests saved before negative ones existed.
    request_type: Mapped[str | None] = mapped_column(Text)
    # For a negative request, and its four conditions (SA 505 paragraph 15).
    only_substantive: Mapped[bool | None] = mapped_column(Boolean)
    low_risk_and_controls: Mapped[bool | None] = mapped_column(Boolean)
    many_small_similar: Mapped[bool | None] = mapped_column(Boolean)
    low_exception_rate: Mapped[bool | None] = mapped_column(Boolean)
    no_reason_to_disregard: Mapped[bool | None] = mapped_column(Boolean)
    # Who did it, as typed. Empty on rows saved before names were kept.
    recorded_by: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = _clock()


class ConfirmationSelection(Base):
    """Why a customer was chosen and how. Recorded once; the app can add and read only."""

    __tablename__ = "confirmation_selection"
    __table_args__ = (UniqueConstraint("confirmation_id"),)

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    confirmation_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("confirmation.id", ondelete="RESTRICT"), nullable=False
    )
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    method: Mapped[str] = mapped_column(Text, nullable=False)
    # Who did it, as typed. Empty on rows saved before names were kept.
    recorded_by: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = _clock()
