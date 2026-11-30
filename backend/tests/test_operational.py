"""Operational ageing rules (provisional). No database."""

from __future__ import annotations

from datetime import date, timedelta

import pytest
from hypothesis import given
from hypothesis import strategies as st

from oak_receivables.services.dates import add_months
from oak_receivables.services.operational import (
    DEFAULT_DAY_LIMITS,
    check_day_limits,
    column_for,
    columns,
)

YEAR_END = date(2026, 3, 31)


def place(bill_date: date | None, unbilled: bool | None = None, end: date = YEAR_END) -> str:
    return column_for(bill_date, unbilled, end, DEFAULT_DAY_LIMITS)


@pytest.mark.parametrize(
    ("days", "column"),
    [
        (0, "days_to_30"),
        (30, "days_to_30"),
        (31, "days_to_60"),
        (60, "days_to_60"),
        (61, "days_to_90"),
        (90, "days_to_90"),
        (91, "days_to_180"),
        (180, "days_to_180"),
        (181, "days_to_365"),
        (365, "days_to_365"),
        (366, "to_2_years"),
    ],
)
def test_day_boundaries(days: int, column: str) -> None:
    assert place(YEAR_END - timedelta(days=days)) == column


@pytest.mark.parametrize(
    ("bill_date", "column"),
    [
        (date(2024, 3, 31), "to_2_years"),  # exactly 2 years
        (date(2024, 3, 30), "years_2_to_3"),
        (date(2023, 3, 31), "years_2_to_3"),  # exactly 3 years
        (date(2023, 3, 30), "over_3_years"),
    ],
)
def test_two_and_three_year_limits(bill_date: date, column: str) -> None:
    assert place(bill_date) == column


def test_example_from_the_specification() -> None:
    assert place(date(2025, 4, 15)) == "days_to_365"  # 350 days


def test_special_columns() -> None:
    assert place(None) == "undated"
    assert place(date(2026, 4, 1)) == "after_year_end"
    assert place(date(2026, 3, 1), True) == "unbilled"
    assert place(None, True) == "unbilled"
    assert place(date(2026, 3, 31), False) == "days_to_30"


def test_add_months_uses_the_last_day_of_a_shorter_month() -> None:
    assert add_months(date(2025, 8, 31), 6) == date(2026, 2, 28)
    assert add_months(date(2024, 2, 29), 12) == date(2025, 2, 28)
    assert add_months(date(2025, 12, 15), 1) == date(2026, 1, 15)


@given(
    st.dates(min_value=date(1900, 1, 1), max_value=date(2100, 1, 1)),
    st.dates(min_value=date(2000, 1, 1), max_value=date(2060, 1, 1)),
    st.lists(st.integers(1, 729), min_size=1, max_size=10, unique=True).map(sorted),
)
def test_every_bill_gets_exactly_one_listed_column(
    bill_date: date, end: date, limits: list[int]
) -> None:
    keys = [c.key for c in columns(limits)]

    assert len(keys) == len(set(keys))
    assert column_for(bill_date, False, end, check_day_limits(limits)) in keys


@given(st.integers(0, 3000), st.integers(0, 3000))
def test_an_older_bill_never_lands_in_a_younger_column(first: int, second: int) -> None:
    keys = [c.key for c in columns(DEFAULT_DAY_LIMITS)]
    younger, older = sorted((first, second))

    assert keys.index(place(YEAR_END - timedelta(days=younger))) <= keys.index(
        place(YEAR_END - timedelta(days=older))
    )


@pytest.mark.parametrize("bad", [[], [0, 30], [30, 30], [60, 30], [730], list(range(1, 12))])
def test_unusable_day_limits_are_refused(bad: list[int]) -> None:
    with pytest.raises(ValueError):
        check_day_limits(bad)


def test_labels_follow_the_limits() -> None:
    assert [c.label for c in columns((45, 100))][:3] == [
        "0-45 days",
        "46-100 days",
        "101 days to 2 years",
    ]
