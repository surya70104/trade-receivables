"""Where a bill belongs in the Schedule III Division II ageing (stage 4D). PROVISIONAL: not
confirmed by a CA (decision DEC-19; rules R-01 to R-08 and R-11; proposals P-03 to P-05, P-19,
P-20). Pure functions: no database.

The starting date is the due date. Only when "No due date agreed" is Yes is it the transaction
date. The bill date is never used. Missing or conflicting information is shown, not guessed."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from oak_receivables.services.dates import add_months
from oak_receivables.services.operational import Column

UNBILLED = "unbilled"
NOT_DUE = "not_due"
UNDER_6M = "under_6_months"
TO_1Y = "months_6_to_1_year"
TO_2Y = "years_1_to_2"
TO_3Y = "years_2_to_3"
OVER_3Y = "over_3_years"
UNDATED = "undated"
UNBILLED_NOT_GIVEN = "unbilled_not_given"

COLUMNS: tuple[Column, ...] = (
    Column(UNBILLED, "Unbilled"),
    Column(NOT_DUE, "Not due"),
    Column(UNDER_6M, "Less than 6 months"),
    Column(TO_1Y, "6 months to 1 year"),
    Column(TO_2Y, "1-2 years"),
    Column(TO_3Y, "2-3 years"),
    Column(OVER_3Y, "More than 3 years"),
    Column(UNDATED, "Undated"),
    Column(UNBILLED_NOT_GIVEN, "Unbilled status not given"),
)

# Printed in section 1 of the paper (DEC-33). Keep it in step with the rules below.
AGE_METHOD: tuple[str, ...] = (
    "Age runs from the due date agreed with the customer, in writing or orally. Where none was "
    "agreed, it runs from the transaction date. The bill date is not used. A bill due on or "
    "after the year-end is Not due.",
    "Exactly 6 months is 6 months to 1 year; exactly 1 year is 1-2 years; exactly 2 years is "
    "2-3 years. Exactly 3 years stays in 2-3 years: More than 3 years means over 3 years.",
    "Ages follow calendar anniversaries, not counts of days. Where a month is shorter, its "
    "last day is the anniversary: from 29 February 2024, one year is reached on 28 February "
    "2025. A system that counts 365 days can put a bill in a different group.",
)

NOT_GIVEN_ROW = "not_given"
_QUALITIES = (
    ("good", "considered good"),
    ("significant_increase", "significant increase in credit risk"),
    ("impaired", "credit impaired"),
)
ROWS: tuple[Column, ...] = (
    *(
        Column(f"{side}_{key}", f"{side.capitalize()} - {label}")
        for side in ("undisputed", "disputed")
        for key, label in _QUALITIES
    ),
    Column(NOT_GIVEN_ROW, "Dispute status or credit quality not given"),
)


@dataclass(frozen=True)
class Dates:
    due_date: date | None
    no_due_date_agreed: bool | None
    transaction_date: date | None


def row_for(disputed: bool | None, credit_quality: str | None) -> str:
    if disputed is None or credit_quality is None:
        return NOT_GIVEN_ROW
    return f"{'disputed' if disputed else 'undisputed'}_{credit_quality}"


def _age_column(start: date, reporting_date: date) -> str:
    """Calendar anniversaries, never a count of days (decision DEC-32). Exactly 6 months, 1 year
    or 2 years moves to the older column. Exactly 3 years stays in "2-3 years"; only later is
    "More than 3 years"."""
    for months, column in ((6, UNDER_6M), (12, TO_1Y), (24, TO_2Y)):
        if reporting_date < add_months(start, months):
            return column
    if reporting_date <= add_months(start, 36):
        return TO_3Y
    return OVER_3Y


def bill_date_column(unbilled: bool | None, billed: date | None, reporting_date: date) -> str:
    """For comparison only, never for disclosure (DEC-40): the same groups counted from the
    bill date. A bill with no date, or dated after the year-end, is not guessed."""
    if unbilled is True:
        return UNBILLED
    if billed is None or billed > reporting_date:
        return UNDATED
    return _age_column(billed, reporting_date)


def column_for(unbilled: bool | None, dates: Dates, reporting_date: date) -> str:
    """The one column a bill belongs in."""
    if unbilled is True:
        return UNBILLED
    if unbilled is None:
        return UNBILLED_NOT_GIVEN
    if dates.due_date is not None:
        if dates.no_due_date_agreed is True:
            return UNDATED  # the two answers contradict each other
        if dates.due_date >= reporting_date:
            return NOT_DUE
        return _age_column(dates.due_date, reporting_date)
    if dates.no_due_date_agreed is not True or dates.transaction_date is None:
        return UNDATED
    if dates.transaction_date > reporting_date:
        return UNDATED  # a transaction after the year-end cannot be aged
    return _age_column(dates.transaction_date, reporting_date)
