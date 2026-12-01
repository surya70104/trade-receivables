from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    BigInteger,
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


class ReconciliationReason(Base):
    """Why the positive bills differed from the book balance. The app can add and read rows
    only. The database rules are in migration 0008."""

    __tablename__ = "reconciliation_reason"

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    period_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("period.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    book_amount: Mapped[Decimal] = mapped_column(Numeric, nullable=False)
    positive_bills: Mapped[Decimal] = mapped_column(Numeric, nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    recorded_by: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("clock_timestamp()")
    )
