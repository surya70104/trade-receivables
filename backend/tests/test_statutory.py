"""Schedule III placement rules (provisional). No database."""

from __future__ import annotations

from datetime import date, timedelta

import pytest
from hypothesis import given
from hypothesis import strategies as st

from oak_receivables.services.statutory import COLUMNS, ROWS, Dates, column_for, row_for

YEAR_END = date(2026, 3, 31)


def by_due(due: date, unbilled: bool | None = False) -> str:
    return column_for(unbilled, Dates(due, None, None), YEAR_END)


def by_transaction(transaction: date) -> str:
    return column_for(False, Dates(None, True, transaction), YEAR_END)


@pytest.mark.parametrize(
    ("due", "column"),
    [
        (date(2026, 4, 30), "not_due"),
        (date(2026, 3, 31), "not_due"),  # due on the year-end
        (date(2026, 3, 30), "under_6_months"),
        (date(2025, 10, 1), "under_6_months"),
        (date(2025, 9, 30), "months_6_to_1_year"),  # exactly 6 months
        (date(2025, 9, 29), "months_6_to_1_year"),
        (date(2025, 4, 1), "months_6_to_1_year"),  # one day short of 1 year
        (date(2025, 3, 31), "years_1_to_2"),  # exactly 1 year
        (date(2025, 3, 30), "years_1_to_2"),
        (date(2024, 4, 1), "years_1_to_2"),  # one day short of 2 years
        (date(2024, 3, 31), "years_2_to_3"),  # exactly 2 years
        (date(2024, 3, 30), "years_2_to_3"),
        (date(2023, 4, 1), "years_2_to_3"),
        (date(2023, 3, 31), "years_2_to_3"),  # exactly 3 years
        (date(2023, 3, 30), "over_3_years"),  # one day more than 3 years
    ],
)
def test_boundaries_from_the_due_date(due: date, column: str) -> None:
    assert by_due(due) == column


@pytest.mark.parametrize(
    ("due", "reporting", "column"),
    [
        # 365 days across a leap day is still one day short of the anniversary.
        (date(2023, 4, 1), date(2024, 3, 31), "months_6_to_1_year"),
        (date(2023, 3, 31), date(2024, 3, 31), "years_1_to_2"),  # 366 days, exactly 1 year
        # 730 days across a leap day is one day short of 2 years.
        (date(2022, 4, 1), date(2024, 3, 31), "years_1_to_2"),
        (date(2022, 3, 31), date(2024, 3, 31), "years_2_to_3"),
        # 1095 days across a leap day is one day short of 3 years; 1096 is exactly 3.
        (date(2021, 3, 31), date(2024, 3, 31), "years_2_to_3"),
        (date(2021, 3, 30), date(2024, 3, 31), "over_3_years"),
        # Where the later month is shorter, its last day is the anniversary.
        (date(2024, 2, 29), date(2025, 2, 27), "months_6_to_1_year"),
        (date(2024, 2, 29), date(2025, 2, 28), "years_1_to_2"),
        (date(2025, 8, 31), date(2026, 2, 27), "under_6_months"),
        (date(2025, 8, 31), date(2026, 2, 28), "months_6_to_1_year"),
        (date(2024, 2, 29), date(2027, 2, 28), "years_2_to_3"),  # exactly 3 years
        (date(2024, 2, 29), date(2027, 3, 1), "over_3_years"),
    ],
)
def test_anniversaries_follow_the_calendar_not_a_count_of_days(
    due: date, reporting: date, column: str
) -> None:
    assert column_for(False, Dates(due, None, None), reporting) == column
    assert column_for(False, Dates(None, True, due), reporting) == column


@pytest.mark.parametrize(
    ("transaction", "column"),
    [
        (YEAR_END, "under_6_months"),
        (date(2025, 10, 1), "under_6_months"),
        (date(2025, 9, 30), "months_6_to_1_year"),
        (date(2020, 1, 1), "over_3_years"),
        (date(2026, 4, 1), "undated"),
    ],
)
def test_transaction_date_when_no_due_date_was_agreed(transaction: date, column: str) -> None:
    assert by_transaction(transaction) == column


@pytest.mark.parametrize(
    "dates",
    [
        Dates(None, None, date(2025, 1, 1)),  # blank is not proof of no terms
        Dates(None, False, date(2025, 1, 1)),
        Dates(None, True, None),
        Dates(date(2025, 1, 1), True, date(2025, 1, 1)),  # contradiction
        Dates(None, None, None),
    ],
)
def test_missing_or_conflicting_information_is_undated(dates: Dates) -> None:
    assert column_for(False, dates, YEAR_END) == "undated"


def test_unbilled_and_not_given() -> None:
    assert by_due(date(2020, 1, 1), True) == "unbilled"
    assert by_due(date(2020, 1, 1), None) == "unbilled_not_given"


def test_rows() -> None:
    assert len(ROWS) == 7
    assert row_for(False, "good") == "undisputed_good"
    assert row_for(True, "impaired") == "disputed_impaired"
    assert row_for(None, "good") == row_for(False, None) == "not_given"


maybe_date = st.none() | st.dates(min_value=date(2015, 1, 1), max_value=date(2030, 1, 1))
maybe_flag = st.none() | st.booleans()


@given(maybe_flag, maybe_date, maybe_flag, maybe_date)
def test_every_combination_lands_in_one_listed_column(
    unbilled: bool | None, due: date | None, no_due: bool | None, transaction: date | None
) -> None:
    assert column_for(unbilled, Dates(due, no_due, transaction), YEAR_END) in {
        c.key for c in COLUMNS
    }


@given(st.integers(1, 2500), st.integers(1, 2500))
def test_older_due_dates_never_land_in_younger_columns(first: int, second: int) -> None:
    order = [c.key for c in COLUMNS]
    younger, older = sorted((first, second))

    assert order.index(by_due(YEAR_END - timedelta(days=younger))) <= order.index(
        by_due(YEAR_END - timedelta(days=older))
    )
