"""The bills of an engagement, year by year, as the ageing, exception and check services
read them."""

from __future__ import annotations

import uuid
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


def load_years(session: Session, engagement_id: uuid.UUID) -> list[Year]:
    """Current year first. One query, so all figures come from the same moment."""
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
    return [
        Year(kind, periods[kind], by_period.get(periods[kind].id, []))
        for kind in kinds
        if kind in periods
    ]
