"""Tie-out checks (stage 4E). PROVISIONAL: not confirmed by a CA (decision DEC-19; proposal
P-06).

The register total each view is compared with comes from a separate sum in the database, so a
view that lost or repeated a bill would not agree with it."""

from __future__ import annotations

import uuid
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from oak_receivables.models import Bill, BookBalance
from oak_receivables.schemas.checks import BookComparison, Check, Checks, YearChecks
from oak_receivables.services.operational_report import operational_ageing
from oak_receivables.services.party_summary import party_summary
from oak_receivables.services.reconciliation import reasons_for, reasons_out
from oak_receivables.services.register import Year, load_years
from oak_receivables.services.settings import read_settings
from oak_receivables.services.statutory_report import year_report

PAISA = Decimal("0.01")
NO_BILLS = "There are no bills for this year."


def agree(code: str, title: str, expected: Decimal, found: Decimal, bills: int) -> Check:
    """Passes only when the two are exactly equal. Nothing to compare is "not checked"."""
    if bills == 0:
        return Check(code=code, title=title, result="not_checked", note=NO_BILLS)
    return Check(
        code=code,
        title=title,
        result="passed" if expected == found else "failed",
        expected=expected,
        found=found,
        difference=found - expected,
    )


def book_check(positive: Decimal, book: Decimal | None, allowed: Decimal, bills: int) -> Check:
    code, title = "C3", "Positive bills agree with the gross book balance"
    note = (
        "Assumes the book balance and the bills are gross, before loss allowance. Credit "
        "balances must be investigated separately."
    )
    if bills == 0 or book is None:
        return Check(
            code=code,
            title=title,
            result="not_checked",
            note=NO_BILLS if bills == 0 else "No book balance has been entered.",
        )
    difference = positive - book
    return Check(
        code=code,
        title=title,
        result="passed" if abs(difference) <= allowed else "failed",
        expected=book,
        found=positive,
        difference=difference,
        allowed_difference=allowed,
        note=note,
    )


def _register(session: Session, year: Year) -> tuple[int, Decimal, Decimal, Decimal]:
    """(count, positive, credit, net), summed by the database."""
    count, positive, credit, net = session.execute(
        select(
            func.count(),
            func.coalesce(func.sum(Bill.amount).filter(Bill.amount > 0), 0),
            func.coalesce(func.sum(Bill.amount).filter(Bill.amount < 0), 0),
            func.coalesce(func.sum(Bill.amount), 0),
        ).where(Bill.period_id == year.period.id)
    ).one()
    return (
        count,
        Decimal(positive).quantize(PAISA),
        Decimal(credit).quantize(PAISA),
        Decimal(net).quantize(PAISA),
    )


def tie_out_checks(session: Session, engagement_id: uuid.UUID) -> Checks:
    years = load_years(session, engagement_id)
    settings = read_settings(session, engagement_id)
    operational = {y.kind: y for y in operational_ageing(session, engagement_id, 1, 0).years}
    # One page large enough for every customer, to add up the summary's rows.
    summary = party_summary(session, engagement_id, 1_000_000, 0)
    out: list[YearChecks] = []
    for year in years:
        count, positive, credit, net = _register(session, year)
        statutory = year_report(year)
        tables = sum((t.total.amount for t in statutory.tables), Decimal("0.00"))
        view = operational[year.kind]
        operational_sum = sum((c.amount for c in view.totals.values()), Decimal("0.00"))
        operational_count = sum(c.bills for c in view.totals.values())
        statutory_count = (
            sum(c.bills for t in statutory.tables for r in t.rows for c in r.cells.values())
            + statutory.credit_balances_outside_tables.bills
        )
        customer_rows = [
            figures
            for row in summary.customers
            if (figures := row.current if year.kind == "current" else row.prior) is not None
        ]
        book = session.scalar(
            select(BookBalance.amount).where(BookBalance.period_id == year.period.id)
        )
        book = None if book is None else book.quantize(PAISA)

        once = agree(
            "C5",
            "Every bill is counted exactly once in each view",
            Decimal(count),
            Decimal(operational_count),
            count,
        )
        if count and statutory_count != count:
            once = once.model_copy(
                update={
                    "result": "failed",
                    "found": Decimal(statutory_count),
                    "difference": Decimal(statutory_count - count),
                }
            )
        checks = [
            agree("C1", "Operational ageing agrees with the bills", net, operational_sum, count),
            agree(
                "C2",
                "Schedule III tables plus credits agree with the bills",
                net,
                statutory.total_in_tables.amount + statutory.credit_balances_outside_tables.amount,
                count,
            ),
            book_check(positive, book, settings.book_tolerance, count),
            agree(
                "C4",
                "Customer summary agrees with the bills",
                net,
                sum((f.net for f in customer_rows), Decimal("0.00")),
                count,
            ),
            once,
            agree(
                "C6",
                "Current, non-current and not-given tables add up",
                statutory.total_in_tables.amount,
                tables,
                count,
            ),
        ]
        reasons = reasons_out(
            reasons_for(session, [year.period.id])[year.period.id], book, positive
        )
        out.append(
            YearChecks(
                kind=year.kind,
                reporting_date=year.period.reporting_date,
                bills=count,
                checks=checks,
                book_comparison=BookComparison(
                    book_balance=book,
                    positive_bills=positive,
                    credit_bills=credit,
                    net_of_all_bills=net,
                    positive_minus_book=None if book is None else positive - book,
                    net_minus_book=None if book is None else net - book,
                    explained=book is not None
                    and positive != book
                    and any(r.applies for r in reasons),
                    reasons=reasons,
                ),
            )
        )
    return Checks(years=out)
