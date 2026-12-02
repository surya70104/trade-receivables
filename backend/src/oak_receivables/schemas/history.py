"""What the change history returns."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel

from oak_receivables.schemas.engagements import PeriodKind


class BalanceChangeOut(BaseModel):
    period: PeriodKind
    amount: Decimal
    recorded_by: str | None = None
    # None for a value saved before history began.
    recorded_at: datetime | None


class SettingChangeOut(BaseModel):
    # None means the standard was in use.
    operational_day_limits: list[int] | None
    book_tolerance: Decimal | None
    recorded_by: str | None = None
    recorded_at: datetime | None


class HistoryOut(BaseModel):
    # Newest first.
    book_balances: list[BalanceChangeOut]
    settings: list[SettingChangeOut]
