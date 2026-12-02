from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Identity,
    Integer,
    Numeric,
    Text,
    Uuid,
    text,
)
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import Mapped, mapped_column

from oak_receivables.db import Base
from oak_receivables.models.common import exact_money


class BookBalanceChange(Base):
    """Each book balance as it was saved. The app can add and read rows only. The database
    rules are in migration 0012."""

    __tablename__ = "book_balance_change"
    __table_args__ = (exact_money("amount"),)

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    period_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("period.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    amount: Mapped[Decimal] = mapped_column(Numeric, nullable=False)
    saved_before_history: Mapped[bool] = mapped_column(Boolean, nullable=False)
    # Who did it, as typed. Empty on rows saved before names were kept.
    recorded_by: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("clock_timestamp()")
    )


class SettingChange(Base):
    """Both settings as they stood after each change. An empty value means the standard."""

    __tablename__ = "setting_change"
    __table_args__ = (
        exact_money("book_tolerance"),
        CheckConstraint("book_tolerance >= 0", name="book_tolerance_not_negative"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    engagement_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("engagement.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    operational_day_limits: Mapped[list[int] | None] = mapped_column(ARRAY(Integer))
    book_tolerance: Mapped[Decimal | None] = mapped_column(Numeric)
    saved_before_history: Mapped[bool] = mapped_column(Boolean, nullable=False)
    # Who did it, as typed. Empty on rows saved before names were kept.
    recorded_by: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("clock_timestamp()")
    )
