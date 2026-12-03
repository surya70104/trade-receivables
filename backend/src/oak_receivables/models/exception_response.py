from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Identity,
    Text,
    Uuid,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from oak_receivables.db import Base


class ExceptionResponse(Base):
    """One response to one flag on one bill. A changed response is a new row; the newest row
    is the current one. The app can add and read rows only (decision DEC-26)."""

    __tablename__ = "exception_response"
    __table_args__ = (
        CheckConstraint("code ~ '^E(0[1-8]|11)$'", name="code_valid"),
        CheckConstraint("status IN ('follow_up', 'reviewed')", name="status_valid"),
        CheckConstraint("btrim(note) <> '' AND char_length(note) <= 2000", name="note_valid"),
    )

    # A growing number: it orders responses even when two have the same time.
    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    bill_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("bill.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    code: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(Text, nullable=False)
    note: Mapped[str] = mapped_column(Text, nullable=False)
    # Who did it, as typed. Empty on rows saved before names were kept.
    recorded_by: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("clock_timestamp()")
    )
