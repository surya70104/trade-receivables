from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import ForeignKey, Text, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from oak_receivables.db import Base
from oak_receivables.models.common import created_column, id_column, not_blank


class Upload(Base):
    """A record of one file upload. The file itself is not stored here."""

    __tablename__ = "upload"
    __table_args__ = (
        UniqueConstraint("engagement_id", "id"),
        not_blank("file_name"),
    )

    id: Mapped[uuid.UUID] = id_column()
    engagement_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("engagement.id", ondelete="RESTRICT"), nullable=False
    )
    file_name: Mapped[str] = mapped_column(Text, nullable=False)
    uploaded_at: Mapped[datetime] = created_column()
