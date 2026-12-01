"""Reasons for a difference between the positive bills and the book balance (stage A1,
DEC-31).

A reason explains two particular amounts. It never changes the check: C3 stays failed when the
difference is more than allowed, and is also shown as explained. If either amount changes, the
reason stays in the history but no longer applies."""

from __future__ import annotations

import uuid
from collections.abc import Iterable
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from oak_receivables.errors import Conflict, NotFound
from oak_receivables.limits import MAX_REASONS_PER_YEAR
from oak_receivables.models import Bill, BookBalance, ReconciliationReason
from oak_receivables.schemas.checks import ReasonOut, ReasonSave
from oak_receivables.schemas.engagements import PeriodKind
from oak_receivables.services.engagements import get_engagement, periods_of
from oak_receivables.services.values import read_amount

PAISA = Decimal("0.01")


def reasons_for(
    session: Session,
    period_ids: Iterable[uuid.UUID],
) -> dict[uuid.UUID, list[ReconciliationReason]]:
    """Newest first."""
    wanted = list(period_ids)
    found: dict[uuid.UUID, list[ReconciliationReason]] = {i: [] for i in wanted}
    if wanted:
        query = (
            select(ReconciliationReason)
            .where(ReconciliationReason.period_id.in_(wanted))
            .order_by(ReconciliationReason.id.desc())
        )
        for row in session.scalars(query):
            found[row.period_id].append(row)
    return found


def reasons_out(
    rows: list[ReconciliationReason], book: Decimal | None, positive: Decimal
) -> list[ReasonOut]:
    """Marks the newest reason given for the amounts as they are now."""
    out: list[ReasonOut] = []
    applied = False
    for row in rows:
        row_book = row.book_amount.quantize(PAISA)
        row_positive = row.positive_bills.quantize(PAISA)
        applies = not applied and row_book == book and row_positive == positive
        applied = applied or applies
        out.append(
            ReasonOut(
                reason=row.reason,
                recorded_by=row.recorded_by,
                book_amount=row_book,
                positive_bills=row_positive,
                difference=row_positive - row_book,
                recorded_at=row.created_at,
                applies=applies,
            )
        )
    return out


def save_reason(
    session: Session, engagement_id: uuid.UUID, kind: PeriodKind, data: ReasonSave
) -> None:
    # The lock keeps the amounts still while they are compared and saved.
    get_engagement(session, engagement_id, lock=True)
    period = periods_of(session, engagement_id).get(kind)
    if period is None:
        raise NotFound(f"This engagement has no {kind} year.")
    book = session.scalar(select(BookBalance.amount).where(BookBalance.period_id == period.id))
    if book is None:
        raise Conflict("No book balance has been entered for this year.")
    positive = Decimal(
        session.scalar(
            select(func.coalesce(func.sum(Bill.amount).filter(Bill.amount > 0), 0)).where(
                Bill.period_id == period.id
            )
        )
        or 0
    ).quantize(PAISA)
    book = book.quantize(PAISA)
    if (read_amount(data.book_amount), read_amount(data.positive_bills)) != (book, positive):
        raise Conflict("The amounts have changed since you looked. Reload and read them again.")
    if book == positive:
        raise Conflict("The two amounts agree, so there is no difference to explain.")
    saved = session.scalar(
        select(func.count())
        .select_from(ReconciliationReason)
        .where(ReconciliationReason.period_id == period.id)
    )
    if (saved or 0) >= MAX_REASONS_PER_YEAR:
        raise Conflict(f"This year has reached {MAX_REASONS_PER_YEAR} saved reasons.")
    session.add(
        ReconciliationReason(
            period_id=period.id,
            book_amount=book,
            positive_bills=positive,
            reason=data.reason,
            recorded_by=data.recorded_by,
        )
    )
    session.flush()
