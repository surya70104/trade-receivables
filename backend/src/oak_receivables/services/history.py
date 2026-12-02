"""The history of book balances and settings, so a later value never erases an earlier one
(the link's "Every trace logged", decision DEC-36). Values only are recorded: without sign-in
there is no checked name to record. Saving a value that is already saved adds nothing."""

from __future__ import annotations

import uuid
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from oak_receivables.errors import Conflict
from oak_receivables.limits import MAX_VALUE_CHANGES
from oak_receivables.models import BookBalanceChange, Period, SettingChange
from oak_receivables.schemas.history import (
    BalanceChangeOut,
    HistoryOut,
    SettingChangeOut,
)

# (own day limits, own allowed difference). None means the standard.
SettingValues = tuple[list[int] | None, Decimal | None]
STANDARD: SettingValues = (None, None)


def _room(saved: int, what: str) -> None:
    if saved >= MAX_VALUE_CHANGES:
        raise Conflict(f"{what} has reached {MAX_VALUE_CHANGES} recorded changes.")


def record_balance(
    session: Session,
    period_id: uuid.UUID,
    previous: Decimal | None,
    new: Decimal,
    recorded_by: str,
) -> None:
    """Call while holding the engagement's lock, before the saved balance is replaced."""
    if previous == new:
        return
    saved = (
        session.scalar(
            select(func.count())
            .select_from(BookBalanceChange)
            .where(BookBalanceChange.period_id == period_id)
        )
        or 0
    )
    _room(saved, "This book balance")
    if saved == 0 and previous is not None:
        session.add(
            BookBalanceChange(period_id=period_id, amount=previous, saved_before_history=True)
        )
        session.flush()
    session.add(
        BookBalanceChange(
            period_id=period_id,
            amount=new,
            saved_before_history=False,
            recorded_by=recorded_by,
        )
    )


def record_settings(
    session: Session,
    engagement_id: uuid.UUID,
    previous: SettingValues,
    new: SettingValues,
    recorded_by: str,
) -> None:
    if previous == new:
        return
    saved = (
        session.scalar(
            select(func.count())
            .select_from(SettingChange)
            .where(SettingChange.engagement_id == engagement_id)
        )
        or 0
    )
    _room(saved, "The settings")
    rows: list[tuple[SettingValues, bool, str | None]] = [(new, False, recorded_by)]
    if saved == 0 and previous != STANDARD:
        rows.insert(0, (previous, True, None))
    for (limits, tolerance), earlier, who in rows:
        session.add(
            SettingChange(
                engagement_id=engagement_id,
                operational_day_limits=limits,
                book_tolerance=tolerance,
                saved_before_history=earlier,
                recorded_by=who,
            )
        )
        session.flush()


def read_history(session: Session, engagement_id: uuid.UUID) -> HistoryOut:
    """Newest first."""
    balances = session.execute(
        select(BookBalanceChange, Period.kind)
        .join(Period, Period.id == BookBalanceChange.period_id)
        .where(Period.engagement_id == engagement_id)
        .order_by(BookBalanceChange.id.desc())
    ).all()
    settings = session.scalars(
        select(SettingChange)
        .where(SettingChange.engagement_id == engagement_id)
        .order_by(SettingChange.id.desc())
    )
    paisa = Decimal("0.01")
    return HistoryOut(
        book_balances=[
            BalanceChangeOut(
                period=kind,
                amount=row.amount.quantize(paisa),
                recorded_by=row.recorded_by,
                recorded_at=None if row.saved_before_history else row.created_at,
            )
            for row, kind in balances
        ],
        settings=[
            SettingChangeOut(
                operational_day_limits=row.operational_day_limits,
                book_tolerance=None
                if row.book_tolerance is None
                else row.book_tolerance.quantize(paisa),
                recorded_by=row.recorded_by,
                recorded_at=None if row.saved_before_history else row.created_at,
            )
            for row in settings
        ],
    )
