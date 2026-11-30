from __future__ import annotations

import uuid
from decimal import Decimal

from sqlalchemy import CheckConstraint, ForeignKey, Integer, Numeric, Uuid
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import Mapped, mapped_column

from oak_receivables.db import Base
from oak_receivables.models.common import exact_money


class EngagementSetting(Base):
    """Settings an engagement has changed. An empty value means the default applies."""

    __tablename__ = "engagement_setting"
    __table_args__ = (
        exact_money("book_tolerance"),
        CheckConstraint("book_tolerance >= 0", name="book_tolerance_not_negative"),
    )

    engagement_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("engagement.id", ondelete="RESTRICT"), primary_key=True
    )
    operational_day_limits: Mapped[list[int] | None] = mapped_column(ARRAY(Integer))
    book_tolerance: Mapped[Decimal | None] = mapped_column(Numeric)
