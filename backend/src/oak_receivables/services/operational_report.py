"""Operational ageing totals by year and customer."""

from __future__ import annotations

import uuid
from collections.abc import Iterable
from decimal import Decimal

from sqlalchemy.orm import Session

from oak_receivables.schemas.ageing import (
    Cell,
    ColumnOut,
    CustomerAgeing,
    OperationalAgeing,
    OperationalYear,
)
from oak_receivables.services import operational
from oak_receivables.services.register import Entry, Year, load_years
from oak_receivables.services.settings import read_settings

ZERO = Decimal("0.00")


def cell(entries: Iterable[Entry]) -> Cell:
    found = list(entries)
    return Cell(
        bills=len(found),
        amount=sum((e.bill.amount for e in found), ZERO).quantize(Decimal("0.01")),
    )


def column_of(entry: Entry, year: Year, limits: tuple[int, ...]) -> str:
    return operational.column_for(
        entry.bill.bill_date, _unbilled(entry), year.period.reporting_date, limits
    )


def _unbilled(entry: Entry) -> bool | None:
    return getattr(entry.bill, "unbilled", None)


def grouped(
    entries: list[Entry], year: Year, limits: tuple[int, ...], keys: list[str]
) -> dict[str, Cell]:
    places: dict[str, list[Entry]] = {key: [] for key in keys}
    for entry in entries:
        places[column_of(entry, year, limits)].append(entry)
    return {key: cell(found) for key, found in places.items()}


def operational_ageing(
    session: Session, engagement_id: uuid.UUID, limit: int, offset: int
) -> OperationalAgeing:
    years = load_years(session, engagement_id)
    limits = read_settings(session, engagement_id).operational_day_limits
    columns = operational.columns(limits)
    keys = [c.key for c in columns]
    out: list[OperationalYear] = []
    for year in years:
        by_code: dict[str, list[Entry]] = {}
        for entry in year.entries:
            by_code.setdefault(entry.bill.party_code, []).append(entry)
        # Largest net total first, then customer code. Totals cover every customer.
        ordered = sorted(by_code.items(), key=lambda item: (-cell(item[1]).amount, item[0]))
        out.append(
            OperationalYear(
                kind=year.kind,
                reporting_date=year.period.reporting_date,
                totals=grouped(year.entries, year, limits, keys),
                total=cell(year.entries),
                total_customers=len(ordered),
                customers=[
                    CustomerAgeing(
                        party_code=code,
                        party_name=found[0].party.name if found[0].party else None,
                        in_customer_list=found[0].party is not None,
                        cells=grouped(found, year, limits, keys),
                        total=cell(found),
                    )
                    for code, found in ordered[offset : offset + limit]
                ],
            )
        )
    return OperationalAgeing(
        columns=[ColumnOut(key=c.key, label=c.label) for c in columns],
        limit=limit,
        offset=offset,
        years=out,
    )
