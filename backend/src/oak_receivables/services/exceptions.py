"""Exception flags (stage 4E). PROVISIONAL: not confirmed by a CA (decision DEC-19; proposal
P-07). They are calculated from the saved bills each time and never change an amount."""

from __future__ import annotations

import uuid
from collections import Counter
from collections.abc import Iterator
from decimal import Decimal

from sqlalchemy.orm import Session

from oak_receivables.schemas.checks import ExceptionItem, ExceptionPage
from oak_receivables.schemas.engagements import PeriodKind
from oak_receivables.services.dates import add_months
from oak_receivables.services.exception_responses import latest_for
from oak_receivables.services.register import Entry, Year, load_years

TITLES: dict[str, str] = {
    "E01": "Undated",
    "E02": "Unclassified customer",
    "E03": "Credit balance",
    "E04": "Duplicate bill number",
    "E05": "Date problem",
    "E06": "Over 3 years old by bill date",
    "E07": "Audit field missing or conflicting",
    "E08": "No due date",
    "E11": "Not a trade receivable",
}

# A missing due date is information, not by itself an error (stage A2, DEC-31).
INFORMATION_ONLY = frozenset({"E08"})

AUDIT_FIELDS: tuple[tuple[str, str], ...] = (
    ("current_status", "current or non-current"),
    ("unbilled", "unbilled"),
    ("disputed", "disputed"),
    ("credit_quality", "credit quality"),
    ("secured", "secured"),
)


def duplicate_keys(year: Year) -> set[tuple[str, str]]:
    counted = Counter(
        (e.bill.party_code, e.bill.bill_number) for e in year.entries if e.bill.bill_number
    )
    return {(code, number) for (code, number), count in counted.items() if number and count > 1}


def flags(entry: Entry, year: Year, duplicates: set[tuple[str, str]]) -> Iterator[tuple[str, str]]:
    """(code, what was found) for one bill, in code order."""
    bill, party = entry.bill, entry.party
    year_end = year.period.reporting_date
    # Only an explicit "unbilled" takes a bill out of the billed-item flags.
    billed = bill.unbilled is not True

    if billed and bill.bill_date is None:
        yield "E01", "The bill date is blank."
    if party is None:
        yield "E02", "The customer code is not in the customer list."
    elif party.classification is None:
        yield "E02", "The customer has no classification."
    if bill.amount < 0:
        yield "E03", "Credit balance: review what it is. It is not in the Schedule III tables."
    if bill.bill_number and (bill.party_code, bill.bill_number) in duplicates:
        yield "E04", "This customer has the same bill number more than once in this year."

    problems = []
    if bill.bill_date is not None and bill.bill_date > year_end:
        problems.append("the bill date is after the year-end")
    if bill.bill_date is not None and bill.due_date is not None and bill.due_date < bill.bill_date:
        problems.append("the due date is before the bill date")
    if bill.due_date is not None and bill.no_due_date_agreed is True:
        problems.append('a due date is given but "No due date agreed" is Yes')
    if (
        bill.due_date is None
        and bill.no_due_date_agreed is True
        and bill.transaction_date is not None
        and bill.transaction_date > year_end
    ):
        problems.append("the transaction date is after the year-end")
    if problems:
        yield "E05", f"Date problem: {'; '.join(problems)}."

    if billed and bill.bill_date is not None and year_end > add_months(bill.bill_date, 36):
        yield "E06", "The bill date is more than 3 years before the year-end."

    missing = [label for field, label in AUDIT_FIELDS if getattr(bill, field) is None]
    notes = [f"not given: {', '.join(missing)}"] if missing else []
    if bill.unbilled is True and bill.bill_date is not None:
        notes.append("marked unbilled but has a bill date")
    if notes:
        yield "E07", f"Audit fields: {'; '.join(notes)}."

    if billed and bill.due_date is None:
        if bill.no_due_date_agreed is True:
            support = (
                "the transaction date is missing"
                if bill.transaction_date is None
                else ("support the transaction date")
            )
            yield "E08", f"Marked as no due date agreed: confirm it, and {support}."
        else:
            yield "E08", "The due date is blank and it is not confirmed that none was agreed."
    if bill.nature == "not_trade":
        what = f" ({bill.description})" if bill.description else ""
        yield (
            "E11",
            (
                f"Marked Not trade{what}: for example interest on a fixed deposit, a loan or a "
                "deposit. Check it, and remove it from the file if it is not a trade receivable."
            ),
        )


def all_items(years: list[Year]) -> list[ExceptionItem]:
    items: list[ExceptionItem] = []
    for year in years:
        duplicates = duplicate_keys(year)
        for entry in year.entries:
            bill = entry.bill
            items += [
                ExceptionItem(
                    code=code,
                    title=TITLES[code],
                    message=message,
                    period=year.kind,
                    bill_id=bill.id,
                    party_code=bill.party_code,
                    party_name=entry.party.name if entry.party else None,
                    ledger=bill.ledger,
                    bill_number=bill.bill_number,
                    bill_date=bill.bill_date,
                    amount=bill.amount.quantize(Decimal("0.01")),
                    severity="information" if code in INFORMATION_ONLY else "attention",
                )
                for code, message in flags(entry, year, duplicates)
            ]
    return items


def exception_page(
    session: Session,
    engagement_id: uuid.UUID,
    period: PeriodKind | None,
    code: str | None,
    limit: int,
    offset: int,
) -> ExceptionPage:
    items = all_items(load_years(session, engagement_id))
    if period is not None:
        items = [i for i in items if i.period == period]
    counted = Counter(i.code for i in items)
    if code is not None:
        items = [i for i in items if i.code == code]
    page = items[offset : offset + limit]
    saved = latest_for(session, (item.bill_id for item in page))
    for item in page:
        found = saved.get((item.bill_id, item.code))
        if found:
            item.response, item.response_count = found
    return ExceptionPage(
        counts={key: counted.get(key, 0) for key in TITLES},
        total=len(items),
        limit=limit,
        offset=offset,
        exceptions=page,
    )


def codes_of_bill(session: Session, engagement_id: uuid.UUID, bill_id: uuid.UUID) -> set[str]:
    """The flags one bill has now."""
    return {
        item.code
        for item in all_items(load_years(session, engagement_id))
        if item.bill_id == bill_id
    }
