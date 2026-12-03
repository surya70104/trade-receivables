from __future__ import annotations

import uuid
from datetime import date, datetime

from sqlalchemy import CheckConstraint, Date, ForeignKey, Text, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from oak_receivables.db import Base
from oak_receivables.models.common import created_column, id_column, not_blank


class Engagement(Base):
    """One audit job."""

    __tablename__ = "engagement"
    __table_args__ = (
        UniqueConstraint("reference"),
        not_blank("reference"),
        not_blank("client_name"),
        CheckConstraint(
            "client_address IS NULL OR (btrim(client_address) <> '' "
            "AND char_length(client_address) <= 500)",
            name="client_address_valid",
        ),
        CheckConstraint(
            "audit_type IN ('statutory', 'tax', 'internal', 'stock', 'bank', 'other')",
            name="audit_type_valid",
        ),
    )

    id: Mapped[uuid.UUID] = id_column()
    reference: Mapped[str] = mapped_column(Text, nullable=False)
    client_name: Mapped[str] = mapped_column(Text, nullable=False)
    # Both empty on engagements created before they were asked for.
    client_address: Mapped[str | None] = mapped_column(Text)
    audit_type: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = created_column()


class Period(Base):
    """The current or prior year of an engagement."""

    __tablename__ = "period"
    __table_args__ = (
        UniqueConstraint("engagement_id", "kind"),
        # Lets other tables require a period of the same engagement.
        UniqueConstraint("engagement_id", "id"),
        CheckConstraint("kind IN ('current', 'prior')", name="kind_valid"),
    )

    id: Mapped[uuid.UUID] = id_column()
    engagement_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("engagement.id", ondelete="RESTRICT"), nullable=False
    )
    kind: Mapped[str] = mapped_column(Text, nullable=False)
    reporting_date: Mapped[date] = mapped_column(Date, nullable=False)
