from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    ForeignKey,
    Identity,
    Numeric,
    Text,
    Uuid,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from oak_receivables.db import Base


class LossAllowance(Base):
    """The loss allowance for one year, as entered from management's own working. The app
    calculates nothing. The newest row of a year is the current one. The app can add and read
    rows only. The database rules are in migration 0015."""

    __tablename__ = "loss_allowance"

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    period_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("period.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    amount: Mapped[Decimal] = mapped_column(Numeric, nullable=False)
    basis: Mapped[str] = mapped_column(Text, nullable=False)
    recorded_by: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("clock_timestamp()")
    )


class PartyDisclosure(Base):
    """Whether a customer is a related party (and which kind) and whether a director or
    officer is interested in it. The newest row for a customer is the current one."""

    __tablename__ = "party_disclosure"

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    engagement_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("engagement.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    party_code: Mapped[str] = mapped_column(Text, nullable=False)
    related_party: Mapped[bool] = mapped_column(Boolean, nullable=False)
    related_category: Mapped[str | None] = mapped_column(Text)
    director_interest: Mapped[bool] = mapped_column(Boolean, nullable=False)
    note: Mapped[str] = mapped_column(Text, nullable=False)
    recorded_by: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("clock_timestamp()")
    )
