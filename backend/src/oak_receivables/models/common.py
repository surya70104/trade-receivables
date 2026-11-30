"""Column and rule helpers shared by the tables."""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, Uuid, func, text
from sqlalchemy.orm import Mapped, mapped_column


def id_column() -> Mapped[uuid.UUID]:
    return mapped_column(Uuid, primary_key=True, server_default=text("gen_random_uuid()"))


def created_column() -> Mapped[datetime]:
    return mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())


def not_blank(column: str) -> CheckConstraint:
    return CheckConstraint(f"btrim({column}) <> ''", name=f"{column}_not_blank")


def exact_money(column: str) -> CheckConstraint:
    """Rupees and paise only. More than two decimals is refused, never silently rounded.
    The size limit also refuses NaN and Infinity, which PostgreSQL ranks above all numbers."""
    return CheckConstraint(
        f"abs({column}) < 10000000000000000 AND {column} = round({column}, 2)",
        name=f"{column}_exact_money",
    )
