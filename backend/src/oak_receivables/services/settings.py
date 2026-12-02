"""Reading and changing an engagement's settings."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from decimal import Decimal

from sqlalchemy.orm import Session

from oak_receivables.models import EngagementSetting
from oak_receivables.services.engagements import get_engagement
from oak_receivables.services.history import STANDARD, record_settings
from oak_receivables.services.operational import DEFAULT_DAY_LIMITS

DEFAULT_TOLERANCE = Decimal("0.00")


@dataclass(frozen=True)
class Settings:
    operational_day_limits: tuple[int, ...]
    book_tolerance: Decimal
    # False when the engagement has saved its own allowed difference.
    tolerance_is_standard: bool = True


def read_settings(session: Session, engagement_id: uuid.UUID) -> Settings:
    row = session.get(EngagementSetting, engagement_id)
    limits = row.operational_day_limits if row else None
    tolerance = row.book_tolerance if row else None
    return Settings(
        tuple(limits) if limits else DEFAULT_DAY_LIMITS,
        DEFAULT_TOLERANCE if tolerance is None else tolerance.quantize(Decimal("0.01")),
        tolerance is None,
    )


def save_settings(
    session: Session,
    engagement_id: uuid.UUID,
    day_limits: tuple[int, ...] | None,
    tolerance: Decimal | None,
    recorded_by: str,
) -> Settings:
    """Replaces both settings. None puts a setting back to its default."""
    get_engagement(session, engagement_id, lock=True)
    row = session.get(EngagementSetting, engagement_id)
    previous = STANDARD if row is None else (row.operational_day_limits, row.book_tolerance)
    new_limits = list(day_limits) if day_limits else None
    record_settings(session, engagement_id, previous, (new_limits, tolerance), recorded_by)
    if row is None:
        row = EngagementSetting(engagement_id=engagement_id)
        session.add(row)
    row.operational_day_limits = new_limits
    row.book_tolerance = tolerance
    session.flush()
    return read_settings(session, engagement_id)
