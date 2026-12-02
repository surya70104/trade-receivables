"""Loss allowance, related-party category and director interest (DEC-44).

Entered by the auditor and kept add-only, so an earlier entry is never lost. The newest entry
for a year, or a customer, is the current one. Nothing is calculated except one subtraction for
display, and nothing here decides a provision or a related-party matter."""

from __future__ import annotations

import uuid
from collections import defaultdict
from decimal import Decimal
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from oak_receivables.errors import Conflict, NotFound
from oak_receivables.limits import MAX_VALUE_CHANGES
from oak_receivables.models import LossAllowance, Party, PartyDisclosure
from oak_receivables.schemas.disclosures import (
    AllowanceOut,
    DisclosureCustomer,
    Disclosures,
    DisclosureTotals,
    DisclosureYear,
    LossAllowanceSave,
    PartyDisclosureSave,
    PartyRecordOut,
)
from oak_receivables.services.engagements import get_engagement, periods_of
from oak_receivables.services.party_summary import Amounts, load_customers

PAISA = Decimal("0.01")
ZERO = Decimal("0.00")


def _allowance(row: LossAllowance) -> AllowanceOut:
    return AllowanceOut(
        amount=row.amount.quantize(PAISA),
        basis=row.basis,
        recorded_by=row.recorded_by,
        recorded_at=row.created_at,
    )


def read_disclosures(session: Session, engagement_id: uuid.UUID) -> Disclosures:
    periods = periods_of(session, engagement_id)
    customers = load_customers(session, engagement_id)
    current = periods["current"]

    entries: dict[uuid.UUID, list[LossAllowance]] = defaultdict(list)
    for allowance_row in session.scalars(
        select(LossAllowance)
        .where(LossAllowance.period_id.in_([p.id for p in periods.values()]))
        .order_by(LossAllowance.id.desc())
    ):
        entries[allowance_row.period_id].append(allowance_row)
    years = []
    for kind in ("current", "prior"):
        period = periods.get(kind)
        if period is None:
            continue
        amounts = [c.years.get(period.id, Amounts()) for c in customers.values()]
        gross = sum((a.positive for a in amounts), ZERO)
        credit = sum((a.credit for a in amounts), ZERO)
        history = [_allowance(r) for r in entries[period.id]]
        newest = history[0] if history else None
        years.append(
            DisclosureYear(
                kind=kind,
                reporting_date=period.reporting_date,
                gross_receivables=gross,
                credit_balances=credit,
                allowance=newest,
                after_allowance=None if newest is None else gross - newest.amount,
                history=history,
            )
        )

    records: dict[str, PartyDisclosure] = {}
    for record_row in session.scalars(
        select(PartyDisclosure)
        .where(PartyDisclosure.engagement_id == engagement_id)
        .order_by(PartyDisclosure.id)
    ):
        records[record_row.party_code] = record_row  # the newest wins
    uploaded = {
        code: flag
        for code, flag in session.execute(
            select(Party.code, Party.director_related).where(Party.engagement_id == engagement_id)
        )
    }
    listed: list[DisclosureCustomer] = []
    for code, customer in customers.items():
        if current.id not in customer.years:
            continue
        flag = uploaded.get(code)
        entry = records.get(code)
        listed.append(
            DisclosureCustomer(
                party_code=code,
                party_name=customer.name,
                in_customer_list=customer.in_list,
                uploaded_director_flag="not_given" if flag is None else ("yes" if flag else "no"),
                net=customer.years[current.id].net,
                record=None
                if entry is None
                else PartyRecordOut(
                    related_party=entry.related_party,
                    related_category=entry.related_category,
                    director_interest=entry.director_interest,
                    note=entry.note,
                    recorded_by=entry.recorded_by,
                    recorded_at=entry.created_at,
                ),
            )
        )
    listed.sort(key=lambda c: (-c.net, c.party_code))
    by_category: dict[str, Decimal] = defaultdict(lambda: ZERO)
    related = director = ZERO
    for c in listed:
        if c.record and c.record.related_party and c.record.related_category:
            related += c.net
            by_category[c.record.related_category] += c.net
        if c.record and c.record.director_interest:
            director += c.net
    return Disclosures(
        years=years,
        customers=listed,
        totals=DisclosureTotals(
            related_party_net=related,
            director_interest_net=director,
            by_category=dict(by_category),
            customers_without_record=sum(1 for c in listed if c.record is None),
        ),
    )


def save_loss_allowance(
    session: Session, engagement_id: uuid.UUID, data: LossAllowanceSave
) -> None:
    get_engagement(session, engagement_id, lock=True)
    period = periods_of(session, engagement_id).get(data.year)
    if period is None:
        raise NotFound(f"This engagement has no {data.year} year.")
    saved = session.scalar(
        select(func.count()).select_from(LossAllowance).where(LossAllowance.period_id == period.id)
    )
    if (saved or 0) >= MAX_VALUE_CHANGES:
        raise Conflict(f"This year has reached {MAX_VALUE_CHANGES} recorded loss allowances.")
    session.add(
        LossAllowance(
            period_id=period.id,
            amount=data.decimal(),
            basis=data.basis,
            recorded_by=data.recorded_by,
        )
    )
    session.flush()


def save_party_disclosure(
    session: Session, engagement_id: uuid.UUID, data: PartyDisclosureSave
) -> None:
    get_engagement(session, engagement_id, lock=True)
    if data.party_code not in load_customers(session, engagement_id):
        raise NotFound("No bill of this engagement has that customer code.")
    saved = session.scalar(
        select(func.count())
        .select_from(PartyDisclosure)
        .where(
            PartyDisclosure.engagement_id == engagement_id,
            PartyDisclosure.party_code == data.party_code,
        )
    )
    if (saved or 0) >= MAX_VALUE_CHANGES:
        raise Conflict(f"This customer has reached {MAX_VALUE_CHANGES} recorded entries.")
    session.add(
        PartyDisclosure(
            engagement_id=engagement_id,
            party_code=data.party_code,
            related_party=data.related_party,
            related_category=data.related_category,
            director_interest=data.director_interest,
            note=data.note,
            recorded_by=data.recorded_by,
        )
    )
    session.flush()


def pending_items(disclosures: dict[str, Any]) -> list[str]:
    """Pending matters for the working paper, from the paper's own copy of the records."""
    found: list[str] = []
    current = next((y for y in disclosures["years"] if y["kind"] == "current"), None)
    if current is not None and current["allowance"] is None:
        found.append("No loss allowance is recorded for the current year")
    missing = disclosures["totals"]["customers_without_record"]
    if missing:
        found.append(
            f"Related-party and director-interest information is not recorded for {missing} "
            f"{'customer' if missing == 1 else 'customers'}"
        )
    return found
