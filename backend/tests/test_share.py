"""The provisional share rule (DEC-17). No database."""

from __future__ import annotations

from decimal import Decimal

import pytest
from hypothesis import given
from hypothesis import strategies as st

from oak_receivables.services.party_summary import positive_net_total, share_of


def test_the_example_from_the_plan() -> None:
    nets = [Decimal("800"), Decimal("400"), Decimal("-200")]
    total = positive_net_total(nets)

    assert total == Decimal("1200")
    assert [str(share_of(n, total)) for n in nets] == ["66.67", "33.33", "None"]


@pytest.mark.parametrize(("net", "total"), [("0", "100"), ("-1", "100"), ("0", "0"), ("-5", "0")])
def test_no_share_for_zero_or_negative(net: str, total: str) -> None:
    assert share_of(Decimal(net), Decimal(total)) is None


def test_halves_round_up() -> None:
    # 1 / 800 = 0.125 per cent
    assert share_of(Decimal("1"), Decimal("800")) == Decimal("0.13")


amounts = st.integers(min_value=-(10**17), max_value=10**17).map(
    lambda paise: Decimal(paise).scaleb(-2)
)


@given(st.lists(amounts, max_size=60))
def test_shares_stay_in_range_and_add_up_apart_from_rounding(nets: list[Decimal]) -> None:
    total = positive_net_total(nets)

    shares = [share_of(n, total) for n in nets]

    given_shares = [s for s in shares if s is not None]
    assert [s is not None for s in shares] == [n > 0 for n in nets]
    assert all(0 <= s <= 100 for s in given_shares)
    if given_shares:
        added = sum(given_shares, Decimal(0))
        assert abs(added - 100) <= Decimal("0.005") * len(given_shares)
