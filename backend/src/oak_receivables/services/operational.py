"""Operational ageing from the bill date (stage 4C). PROVISIONAL: not confirmed by a CA
(decision DEC-19; proposals P-01, P-02, P-05, P-14). This is not the Schedule III ageing.

Age in days = reporting date - bill date. The day limits can be changed. The 2-year and 3-year
limits are fixed calendar limits; a bill exactly 2 or 3 years old stays in the younger band."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date

from oak_receivables.services.dates import add_months

DEFAULT_DAY_LIMITS: tuple[int, ...] = (30, 60, 90, 180, 365)
MAX_LIMITS = 10
# Below two years in any calendar, so day bands never run into the fixed 2-year limit.
HIGHEST_DAY_LIMIT = 729

UNDATED = "undated"
AFTER_YEAR_END = "after_year_end"
UNBILLED = "unbilled"
TO_TWO_YEARS = "to_2_years"
TWO_TO_THREE = "years_2_to_3"
OVER_THREE = "over_3_years"


@dataclass(frozen=True)
class Column:
    key: str
    label: str


def check_day_limits(limits: Sequence[int]) -> tuple[int, ...]:
    found = tuple(limits)
    if not 1 <= len(found) <= MAX_LIMITS:
        raise ValueError(f"give between 1 and {MAX_LIMITS} day limits")
    if found[0] < 1 or found[-1] > HIGHEST_DAY_LIMIT:
        raise ValueError(f"day limits must be between 1 and {HIGHEST_DAY_LIMIT}")
    if any(later <= earlier for earlier, later in zip(found, found[1:], strict=False)):
        raise ValueError("day limits must increase")
    return found


def columns(limits: Sequence[int]) -> list[Column]:
    result: list[Column] = []
    start = 0
    for limit in limits:
        result.append(Column(f"days_to_{limit}", f"{start}-{limit} days"))
        start = limit + 1
    result += [
        Column(TO_TWO_YEARS, f"{start} days to 2 years"),
        Column(TWO_TO_THREE, "2-3 years"),
        Column(OVER_THREE, "Over 3 years"),
        Column(UNDATED, "Undated"),
        Column(AFTER_YEAR_END, "Dated after year-end"),
        Column(UNBILLED, "Unbilled"),
    ]
    return result


def column_for(
    bill_date: date | None, unbilled: bool | None, reporting_date: date, limits: Sequence[int]
) -> str:
    """The one column a bill belongs in. Only an explicit "unbilled" goes to Unbilled."""
    if unbilled is True:
        return UNBILLED
    if bill_date is None:
        return UNDATED
    if bill_date > reporting_date:
        return AFTER_YEAR_END
    days = (reporting_date - bill_date).days
    for limit in limits:
        if days <= limit:
            return f"days_to_{limit}"
    if reporting_date <= add_months(bill_date, 24):
        return TO_TWO_YEARS
    if reporting_date <= add_months(bill_date, 36):
        return TWO_TO_THREE
    return OVER_THREE
