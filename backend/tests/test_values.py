from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

import pytest
from hypothesis import given
from hypothesis import strategies as st

from oak_receivables.services.values import ValueRefused, read_amount, read_date, read_text


@given(st.integers(min_value=-(10**14) + 1, max_value=10**14 - 1))
def test_any_number_cell_in_range_keeps_its_exact_paise(paise: int) -> None:
    expected = Decimal(paise) / 100
    if abs(expected) >= Decimal("10000000000000"):
        return

    assert read_amount(paise / 100) == expected


@given(st.integers(min_value=-(10**18) + 1, max_value=10**18 - 1))
def test_text_amounts_are_exact_up_to_the_database_limit(paise: int) -> None:
    expected = Decimal(paise).scaleb(-2)

    assert read_amount(str(expected)) == expected


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (0.1 + 0.2, "0.30"),
        (1234.5600000000002, "1234.56"),
        (-500, "-500.00"),
        (0, "0.00"),
        (" 10.5 ", "10.50"),
    ],
)
def test_amounts_that_are_accepted(value: object, expected: str) -> None:
    assert str(read_amount(value)) == expected


@pytest.mark.parametrize(
    "value",
    [
        100.255,
        "100.255",
        1.005,
        "1,000",
        "₹100",
        "(100)",
        "1e3",
        "",
        None,
        True,
        float("nan"),
        float("inf"),
        10000000000000.0,
        "10000000000000000",
        date(2026, 1, 1),
        "١٢",
    ],
)
def test_amounts_that_are_refused(value: object) -> None:
    with pytest.raises(ValueRefused):
        read_amount(value)


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (datetime(2025, 4, 15), date(2025, 4, 15)),
        (date(2025, 4, 15), date(2025, 4, 15)),
        ("2025-04-15", date(2025, 4, 15)),
        (None, None),
        ("  ", None),
    ],
)
def test_dates_that_are_accepted(value: object, expected: date | None) -> None:
    assert read_date(value) == expected


@pytest.mark.parametrize(
    "value",
    [
        "15-04-2025",
        "01/02/2026",
        "2025-02-30",
        "April 2025",
        45762,
        datetime(2025, 4, 15, 9),
        date(1899, 12, 31),
    ],
)
def test_dates_that_are_refused(value: object) -> None:
    with pytest.raises(ValueRefused):
        read_date(value)


@pytest.mark.parametrize(
    ("value", "expected"),
    [(" 00123 ", "00123"), (123, "123"), (123.0, "123"), ("", None), (None, None)],
)
def test_text_that_is_accepted(value: object, expected: str | None) -> None:
    assert read_text(value) == expected


@pytest.mark.parametrize("value", [12.5, True, date(2026, 1, 1), 10**15, "x" * 201, "a\x00b"])
def test_text_that_is_refused(value: object) -> None:
    with pytest.raises(ValueRefused):
        read_text(value)
