from __future__ import annotations

import uuid

from sqlalchemy import ForeignKey, Text, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from oak_receivables.db import Base
from oak_receivables.models.common import id_column, not_blank


class Party(Base):
    """The Party Master: one row per customer of an engagement.

    Classification is not stored yet: its meaning is open (question Q-06)."""

    __tablename__ = "party"
    __table_args__ = (
        UniqueConstraint("engagement_id", "code"),
        # Lets a bill require a party of the same engagement with the same code.
        UniqueConstraint("engagement_id", "id", "code"),
        not_blank("code"),
        not_blank("name"),
    )

    id: Mapped[uuid.UUID] = id_column()
    engagement_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("engagement.id", ondelete="RESTRICT"), nullable=False
    )
    code: Mapped[str] = mapped_column(Text, nullable=False)
    name: Mapped[str] = mapped_column(Text, nullable=False)
