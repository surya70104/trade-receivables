"""Procedure cards, evidence, paper text and sign-off (stage 7, decision DEC-28). The app can
add and read these rows only. The database rules for them are in migration 0006."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Any

from sqlalchemy import (
    BigInteger,
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Identity,
    Integer,
    LargeBinary,
    Text,
    UniqueConstraint,
    Uuid,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from oak_receivables.db import Base
from oak_receivables.models.common import id_column


def _clock() -> Mapped[datetime]:
    return mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("clock_timestamp()")
    )


def _number() -> Mapped[int]:
    return mapped_column(BigInteger, Identity(always=True), primary_key=True)


def _engagement() -> Mapped[uuid.UUID]:
    return mapped_column(
        Uuid, ForeignKey("engagement.id", ondelete="RESTRICT"), nullable=False, index=True
    )


def _card() -> Mapped[uuid.UUID]:
    return mapped_column(
        Uuid, ForeignKey("procedure_card.id", ondelete="RESTRICT"), nullable=False, index=True
    )


class ProcedureCard(Base):
    __tablename__ = "procedure_card"
    __table_args__ = (UniqueConstraint("engagement_id", "number"),)

    id: Mapped[uuid.UUID] = id_column()
    engagement_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("engagement.id", ondelete="RESTRICT"), nullable=False
    )
    number: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = _clock()


class ProcedureVersion(Base):
    """What one card said from one moment on. The newest row is the current one."""

    __tablename__ = "procedure_version"

    id: Mapped[int] = _number()
    card_id: Mapped[uuid.UUID] = _card()
    title: Mapped[str] = mapped_column(Text, nullable=False)
    objective: Mapped[str] = mapped_column(Text, nullable=False)
    work_done: Mapped[str] = mapped_column(Text, nullable=False)
    finding: Mapped[str] = mapped_column(Text, nullable=False)
    outcome: Mapped[str] = mapped_column(Text, nullable=False)
    withdrawn: Mapped[bool] = mapped_column(Boolean, nullable=False)
    done_by: Mapped[str] = mapped_column(Text, nullable=False)
    # Empty only on versions saved before these were recorded.
    test_date: Mapped[date | None] = mapped_column(Date)
    evidence_examined: Mapped[str | None] = mapped_column(Text)
    standard: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = _clock()


class EvidenceFile(Base):
    __tablename__ = "evidence_file"

    id: Mapped[uuid.UUID] = id_column()
    card_id: Mapped[uuid.UUID] = _card()
    file_name: Mapped[str] = mapped_column(Text, nullable=False)
    size: Mapped[int] = mapped_column(Integer, nullable=False)
    sha256: Mapped[str] = mapped_column(Text, nullable=False)
    # Loaded only when the file is downloaded.
    content: Mapped[bytes] = mapped_column(LargeBinary, nullable=False, deferred=True)
    added_by: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = _clock()


class PaperText(Base):
    """The scope or conclusion. The newest row of each kind is the current one."""

    __tablename__ = "paper_text"

    id: Mapped[int] = _number()
    engagement_id: Mapped[uuid.UUID] = _engagement()
    kind: Mapped[str] = mapped_column(Text, nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    source: Mapped[str] = mapped_column(Text, nullable=False)
    model: Mapped[str | None] = mapped_column(Text)
    saved_by: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = _clock()


class PaperSignature(Base):
    """A typed signature. The app does not check who typed the name."""

    __tablename__ = "paper_signature"
    __table_args__ = (UniqueConstraint("prepared_id"),)

    id: Mapped[int] = _number()
    engagement_id: Mapped[uuid.UUID] = _engagement()
    action: Mapped[str] = mapped_column(Text, nullable=False)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    note: Mapped[str] = mapped_column(Text, nullable=False)
    content_hash: Mapped[str] = mapped_column(Text, nullable=False)
    snapshot: Mapped[dict[str, Any] | None] = mapped_column(JSONB(none_as_null=True))
    # On a review: what the reviewer reviewed.
    reviewed: Mapped[str | None] = mapped_column(Text)
    prepared_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("paper_signature.id", ondelete="RESTRICT")
    )
    created_at: Mapped[datetime] = _clock()
