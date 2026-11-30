"""Customer totals for both years (stage 4B, decision DEC-17).

Positive and credit amounts are kept apart, so a credit never disappears inside a net total.
Everything is calculated from the saved bills with exact decimals; nothing is stored.

The share rule is PROVISIONAL until a CA confirms it (proposal P-18):
    share = the customer's positive net total / all positive customer net totals x 100
A customer whose net total is zero or negative has no share."""

from __future__ import annotations

import uuid
from collections.abc import Iterable
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import and_, func, select
from sqlalchemy.orm import Session

from oak_receivables.models import Bill, Party
from oak_receivables.schemas.party_summary import (
    CustomerAmounts,
    CustomerSummary,
    PartySummary,
    YearSummary,
    YearTotals,
)
from oak_receivables.services.engagements import get_engagement, periods_of

PAISA = Decimal("0.01")
ZERO = Decimal("0.00")


@dataclass(frozen=True)
class Amounts:
    bills: int = 0
    positive: Decimal = ZERO
    credit: Decimal = ZERO

    @property
    def net(self) -> Decimal:
        return self.positive + self.credit


def positive_net_total(nets: Iterable[Decimal]) -> Decimal:
    return sum((net for net in nets if net > 0), ZERO)


def share_of(net: Decimal, positive_total: Decimal) -> Decimal | None:
    """Percentage with 2 decimals, halves rounded up. None when there is no share."""
    if net <= 0 or positive_total <= 0:
        return None
    return (net * 100 / positive_total).quantize(PAISA, rounding=ROUND_HALF_UP)


@dataclass
class Customer:
    name: str | None
    in_list: bool
    years: dict[uuid.UUID, Amounts]


def load_customers(session: Session, engagement_id: uuid.UUID) -> dict[str, Customer]:
    """One query, so all figures come from the same moment."""
    rows = session.execute(
        select(
            Bill.party_code,
            Bill.period_id,
            func.max(Party.name),
            func.bool_and(Bill.party_id.is_not(None)),
            func.count(),
            func.coalesce(func.sum(Bill.amount).filter(Bill.amount > 0), 0),
            func.coalesce(func.sum(Bill.amount).filter(Bill.amount < 0), 0),
        )
        .outerjoin(
            Party, and_(Party.id == Bill.party_id, Party.engagement_id == Bill.engagement_id)
        )
        .where(Bill.engagement_id == engagement_id)
        .group_by(Bill.party_code, Bill.period_id)
    ).all()
    customers: dict[str, Customer] = {}
    for code, period_id, name, in_list, bills, positive, credit in rows:
        customer = customers.setdefault(code, Customer(None, True, {}))
        customer.name = customer.name or name
        customer.in_list = customer.in_list and bool(in_list)
        customer.years[period_id] = Amounts(
            bills, Decimal(positive).quantize(PAISA), Decimal(credit).quantize(PAISA)
        )
    return customers


def party_summary(
    session: Session, engagement_id: uuid.UUID, limit: int, offset: int
) -> PartySummary:
    get_engagement(session, engagement_id)
    periods = periods_of(session, engagement_id)
    customers = load_customers(session, engagement_id)
    current_id = periods["current"].id

    # Year totals and shares always cover every customer, not only the page returned.
    years: list[YearSummary] = []
    positive_totals: dict[uuid.UUID, Decimal] = {}
    for kind in ("current", "prior"):
        period = periods.get(kind)
        if period is None:
            continue
        amounts = [c.years.get(period.id, Amounts()) for c in customers.values()]
        positive_totals[period.id] = positive_net_total(a.net for a in amounts)
        years.append(
            YearSummary(
                kind=kind,
                reporting_date=period.reporting_date,
                totals=YearTotals(
                    bills=sum(a.bills for a in amounts),
                    positive=sum((a.positive for a in amounts), ZERO),
                    credit=sum((a.credit for a in amounts), ZERO),
                    net=sum((a.net for a in amounts), ZERO),
                    positive_net_total=positive_totals[period.id],
                ),
            )
        )

    def figures(customer: Customer, kind: str) -> CustomerAmounts | None:
        period = periods.get(kind)
        if period is None:
            return None
        amounts = customer.years.get(period.id, Amounts())
        return CustomerAmounts(
            bills=amounts.bills,
            positive=amounts.positive,
            credit=amounts.credit,
            net=amounts.net,
            share_percent=share_of(amounts.net, positive_totals[period.id]),
        )

    # Largest current-year net total first, then customer code.
    ordered = sorted(
        customers.items(),
        key=lambda item: (-item[1].years.get(current_id, Amounts()).net, item[0]),
    )
    page: list[CustomerSummary] = []
    for code, customer in ordered[offset : offset + limit]:
        current = figures(customer, "current")
        if current is None:  # every engagement has a current year
            raise RuntimeError("the engagement has no current year")
        page.append(
            CustomerSummary(
                party_code=code,
                party_name=customer.name,
                in_customer_list=customer.in_list,
                current=current,
                prior=figures(customer, "prior"),
            )
        )
    return PartySummary(
        total_customers=len(customers),
        limit=limit,
        offset=offset,
        share_rule_status="provisional: not yet confirmed by a CA",
        years=years,
        customers=page,
    )
