"""The bills of an engagement, year by year, as the ageing, exception and check services
read them."""

from __future__ import annotations

import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass

from sqlalchemy import and_, select
from sqlalchemy.orm import Session

from oak_receivables.models import Bill, Party, Period
from oak_receivables.schemas.engagements import PeriodKind
from oak_receivables.services.engagements import get_engagement, periods_of


@dataclass(frozen=True)
class Entry:
    bill: Bill
    # None when the bill's code is not in the customer list.
    party: Party | None


@dataclass(frozen=True)
class Year:
    kind: PeriodKind
    period: Period
    entries: list[Entry]


REMEMBERED = "oak_bill_years"


@contextmanager
def bills_read_once(session: Session) -> Iterator[None]:
    """While a report that changes nothing is built, the bills are read once and shared by
    all its parts. Only for a caller that holds the engagement still. Forgotten at the
    end, so no later request sees old bills."""
    if REMEMBERED in session.info:
        yield
        return
    session.info[REMEMBERED] = {}
    try:
        yield
    finally:
        del session.info[REMEMBERED]


def load_years(session: Session, engagement_id: uuid.UUID) -> list[Year]:
    """Current year first. One query, so all figures come from the same moment."""
    remembered = session.info.get(REMEMBERED)
    if remembered is not None and engagement_id in remembered:
        return list(remembered[engagement_id])
    get_engagement(session, engagement_id)
    periods = periods_of(session, engagement_id)
    rows = session.execute(
        select(Bill, Party)
        .outerjoin(
            Party, and_(Party.id == Bill.party_id, Party.engagement_id == Bill.engagement_id)
        )
        .where(Bill.engagement_id == engagement_id)
        .order_by(Bill.party_code, Bill.bill_date.nulls_last(), Bill.bill_number, Bill.id)
    ).all()
    by_period: dict[uuid.UUID, list[Entry]] = {}
    for bill, party in rows:
        by_period.setdefault(bill.period_id, []).append(Entry(bill, party))
    kinds: tuple[PeriodKind, ...] = ("current", "prior")
    years = [
        Year(kind, periods[kind], by_period.get(periods[kind].id, []))
        for kind in kinds
        if kind in periods
    ]
    if remembered is not None:
        remembered[engagement_id] = years
    return list(years)
