"""The planning and completion sections of an engagement (DEC-45): acceptance, the engagement
letter, understanding the entity, materiality, risks and response, receipts after the year-end
and the management representation letter. The app can add and read these rows only, so every
saved version stays. The newest row of a section is the current one. The database rules are in
migration 0018."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import BigInteger, DateTime, ForeignKey, Identity, Index, Text, Uuid, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from oak_receivables.db import Base


class AuditSectionRecord(Base):
    __tablename__ = "audit_section_record"
    __table_args__ = (
        Index("ix_audit_section_record_engagement_section", "engagement_id", "section"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    engagement_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("engagement.id", ondelete="RESTRICT"), nullable=False
    )
    section: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(Text, nullable=False)
    # The answers as typed, checked against the section's fields before saving.
    answers: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    recorded_by: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("clock_timestamp()")
    )
