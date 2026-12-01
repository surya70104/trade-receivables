"""The provisional Schedule III tables: current, non-current and "not given", for both years.

Credit balances are NOT in the tables; their total is shown beside them (proposal P-20).
Zero amounts stay in the tables."""

from __future__ import annotations

import uuid
from collections.abc import Callable, Iterable
from decimal import Decimal

from sqlalchemy.orm import Session

from oak_receivables.schemas.ageing import Cell, ColumnOut
from oak_receivables.schemas.statutory import (
    ComparisonRow,
    StatutoryAgeing,
    StatutoryRow,
    StatutoryTable,
    StatutoryYear,
)
from oak_receivables.services import statutory
from oak_receivables.services.operational_report import cell
from oak_receivables.services.register import Entry, Year, load_years

TABLES: tuple[tuple[str, str, str | None], ...] = (
    ("current", "Current trade receivables", "current"),
    ("non_current", "Non-current trade receivables", "non_current"),
    ("not_given", "Current or non-current not given", None),
)


def column_of(entry: Entry, year: Year) -> str:
    bill = entry.bill
    return statutory.column_for(
        bill.unbilled,
        statutory.Dates(bill.due_date, bill.no_due_date_agreed, bill.transaction_date),
        year.period.reporting_date,
    )


def row_of(entry: Entry) -> str:
    return statutory.row_for(entry.bill.disputed, entry.bill.credit_quality)


def is_credit(entry: Entry) -> bool:
    return entry.bill.amount < 0


def _split(
    entries: Iterable[Entry], keys: Iterable[str], key_of: Callable[[Entry], str]
) -> dict[str, list[Entry]]:
    places: dict[str, list[Entry]] = {key: [] for key in keys}
    for entry in entries:
        places[key_of(entry)].append(entry)
    return places


def _table(key: str, label: str, entries: list[Entry], year: Year) -> StatutoryTable:
    columns = [c.key for c in statutory.COLUMNS]

    def cells(found: list[Entry]) -> dict[str, Cell]:
        placed = _split(found, columns, lambda e: column_of(e, year))
        return {k: cell(v) for k, v in placed.items()}

    by_row = _split(entries, [r.key for r in statutory.ROWS], row_of)
    return StatutoryTable(
        key=key,
        label=label,
        rows=[
            StatutoryRow(
                key=r.key, label=r.label, cells=cells(by_row[r.key]), total=cell(by_row[r.key])
            )
            for r in statutory.ROWS
        ],
        column_totals=cells(entries),
        total=cell(entries),
    )


def _classification(entry: Entry) -> str:
    quality, secured = entry.bill.credit_quality, entry.bill.secured
    if quality is None:
        return "quality_not_given"
    if quality != "good":
        return quality
    if secured is None:
        return "good_security_not_given"
    return "good_secured" if secured else "good_unsecured"


SUB_CLASSES = (
    "good_secured",
    "good_unsecured",
    "good_security_not_given",
    "significant_increase",
    "impaired",
    "quality_not_given",
)


def _director(entry: Entry) -> str:
    flag = entry.party.director_related if entry.party else None
    return "not_given" if flag is None else ("yes" if flag else "no")


def missing_information(debits: list[Entry], year: Year) -> list[str]:
    """What stops the tables being complete. Counted in bills."""
    checks: tuple[tuple[str, Callable[[Entry], bool]], ...] = (
        (
            "undated or conflicting dates",
            lambda e: column_of(e, year) == statutory.UNDATED,
        ),
        ("unbilled status not given", lambda e: e.bill.unbilled is None),
        (
            "dispute status or credit quality not given",
            lambda e: row_of(e) == statutory.NOT_GIVEN_ROW,
        ),
        ("current or non-current not given", lambda e: e.bill.current_status is None),
        (
            "security not given for a good receivable",
            lambda e: e.bill.credit_quality == "good" and e.bill.secured is None,
        ),
        ("director relationship not given", lambda e: _director(e) == "not_given"),
        (
            "marked unbilled but has a bill date",
            lambda e: e.bill.unbilled is True and e.bill.bill_date is not None,
        ),
    )
    result = []
    for label, applies in checks:
        count = sum(1 for e in debits if applies(e))
        if count:
            result.append(f"{label}: {count} bill(s)")
    return result


def bill_date_comparison(debits: list[Entry], year: Year) -> list[ComparisonRow]:
    """Both ways of counting, over exactly the bills in the tables."""
    keys = [c.key for c in statutory.COLUMNS]
    disclosed = _split(debits, keys, lambda e: column_of(e, year))
    by_bill_date = _split(
        debits,
        keys,
        lambda e: statutory.bill_date_column(
            e.bill.unbilled, e.bill.bill_date, year.period.reporting_date
        ),
    )
    return [
        ComparisonRow(
            key=c.key,
            label=c.label,
            for_disclosure=cell(disclosed[c.key]),
            from_bill_date=cell(by_bill_date[c.key]),
        )
        for c in statutory.COLUMNS
    ]


def year_report(year: Year) -> StatutoryYear:
    debits = [e for e in year.entries if not is_credit(e)]
    credits = [e for e in year.entries if is_credit(e)]
    missing = missing_information(debits, year)
    classes = _split(debits, SUB_CLASSES, _classification)
    directors = _split(debits, ("yes", "no", "not_given"), _director)
    return StatutoryYear(
        kind=year.kind,
        reporting_date=year.period.reporting_date,
        tables=[
            _table(key, label, [e for e in debits if e.bill.current_status == status], year)
            for key, label, status in TABLES
        ],
        total_in_tables=cell(debits),
        credit_balances_outside_tables=cell(credits),
        net_of_all_bills=sum((e.bill.amount for e in year.entries), Decimal("0.00")).quantize(
            Decimal("0.01")
        ),
        sub_classification={k: cell(v) for k, v in classes.items()},
        director_related={k: cell(v) for k, v in directors.items()},
        information_complete=not missing,
        disclosure_status=(
            "Not ready for disclosure: information is missing or conflicting."
            if missing
            else "No missing information found. Still provisional: not confirmed by a CA."
        ),
        missing_information=missing,
        bill_date_comparison=bill_date_comparison(debits, year),
    )


def statutory_ageing(session: Session, engagement_id: uuid.UUID) -> StatutoryAgeing:
    return StatutoryAgeing(
        columns=[ColumnOut(key=c.key, label=c.label) for c in statutory.COLUMNS],
        years=[year_report(year) for year in load_years(session, engagement_id)],
    )
