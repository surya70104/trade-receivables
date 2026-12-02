"""Exceptions and tie-out checks against the test database."""

from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal
from typing import Any

import pytest
from fastapi.testclient import TestClient

from oak_receivables.services import checks as check_service
from oak_receivables.services.checks import agree, book_check
from oak_receivables.services.register import load_years
from tests.excel import bill
from tests.test_api_operational import get
from tests.test_api_statutory import customer, full, loaded
from tests.test_api_upload import client, make  # noqa: F401  (client is a fixture)


def codes_by_bill(client: TestClient, engagement: str) -> dict[str, list[str]]:  # noqa: F811
    result = get(client, engagement, "exceptions?limit=500")
    found: dict[str, list[str]] = {}
    for item in result["exceptions"]:
        found.setdefault(str(item["bill_number"]), []).append(item["code"])
    return found


def by_code(year: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {c["code"]: c for c in year["checks"]}


def test_each_exception_rule(client: TestClient) -> None:  # noqa: F811
    engagement = loaded(
        client,
        [
            full(Bill_number="clean"),
            full(Bill_number="undated", Bill_date=None),
            full(Bill_number="unknown", Customer_code="ghost"),
            full(Bill_number="unclassified", Customer_code="C002"),
            full(Bill_number="credit", Amount=-5),
            full(Bill_number="twice"),
            full(Bill_number="twice"),
            full(Bill_number="future", Bill_date=date(2026, 4, 1)),
            full(Bill_number="backwards", **{"Due date": date(2025, 4, 1)}),
            full(Bill_number="conflict", **{"No due date agreed": "Yes"}),
            full(Bill_number="old", Bill_date=date(2023, 3, 30)),
            full(Bill_number="threeyears", Bill_date=date(2023, 3, 31)),
            full(Bill_number="nofield", Disputed=None),
            full(Bill_number="nodue", **{"Due date": None}),
            full(
                Bill_number="agreednone",
                **{"Due date": None, "No due date agreed": "Yes", "Transaction date": "2025-04-15"},
            ),
            full(Bill_number="unbilledok", Unbilled="Yes", Bill_date=None, **{"Due date": None}),
        ],
        [customer("C001"), customer("C002", Classification=None)],
    )

    found = codes_by_bill(client, engagement)

    assert found == {
        "undated": ["E01"],
        "unknown": ["E02"],
        "unclassified": ["E02"],
        "credit": ["E03"],
        "twice": ["E04", "E04"],
        "future": ["E05"],
        "backwards": ["E05"],
        "conflict": ["E05"],
        "old": ["E06"],
        "nofield": ["E07"],
        "nodue": ["E08"],
        "agreednone": ["E08"],
    }


def test_exception_filters_counts_and_amounts(client: TestClient) -> None:  # noqa: F811
    engagement = loaded(
        client,
        [
            bill(Bill_number="1", Amount=-7),
            bill(Bill_number="2", Amount=3, Period="prior"),
        ],
        [customer("C001")],
    )

    everything = get(client, engagement, "exceptions?limit=500")
    only = get(client, engagement, "exceptions?code=E03")
    prior = get(client, engagement, "exceptions?period=prior")
    page = get(client, engagement, "exceptions?limit=2&offset=1")

    assert everything["status"].startswith("Provisional")
    assert everything["counts"]["E07"] == 2 and everything["counts"]["E03"] == 1
    assert (only["total"], only["exceptions"][0]["amount"]) == (1, "-7.00")
    assert {i["period"] for i in prior["exceptions"]} == {"prior"}
    assert page["exceptions"] == everything["exceptions"][1:3]
    assert client.get(f"/api/engagements/{engagement}/exceptions?code=E99").status_code == 422
    assert [b["amount"] for b in get(client, engagement, "bills")["bills"]] == ["-7.00"]


def test_checks_pass_and_book_difference_is_always_shown(client: TestClient) -> None:  # noqa: F811
    engagement = loaded(
        client,
        [full(Amount=1000), full(Amount=-200), full(Amount=0.5, Customer_code="ghost")],
        [customer("C001")],
    )
    url = f"/api/engagements/{engagement}/periods/current/book-balance"
    assert (
        client.put(url, json={"amount": "1001.00", "recorded_by": "Asha Made-up"}).status_code
        == 200
    )
    # The standard is now 0.00; this engagement saves its own 1.00.
    client.put(
        f"/api/engagements/{engagement}/settings",
        json={"book_tolerance": "1.00", "recorded_by": "Asha Made-up"},
    )

    result = get(client, engagement, "checks")

    current, prior = result["years"]
    checks = by_code(current)
    assert {k: v["result"] for k, v in checks.items()} == dict.fromkeys(
        ["C1", "C2", "C3", "C4", "C5", "C6"], "passed"
    )
    assert (checks["C3"]["difference"], checks["C3"]["allowed_difference"]) == ("-0.50", "1.00")
    assert current["book_comparison"] == {
        "book_balance": "1001.00",
        "positive_bills": "1000.50",
        "credit_bills": "-200.00",
        "net_of_all_bills": "800.50",
        "positive_minus_book": "-0.50",
        "net_minus_book": "-200.50",
        "explained": False,
        "reasons": [],
    }
    assert {c["result"] for c in prior["checks"]} == {"not_checked"}


@pytest.mark.parametrize(
    ("book", "result"),
    [("101.00", "passed"), ("99.00", "passed"), ("101.01", "failed"), ("98.99", "failed")],
)
def test_book_tolerance_edges(client: TestClient, book: str, result: str) -> None:  # noqa: F811
    engagement = loaded(client, [full(Amount=100)], [customer("C001")])
    client.put(
        f"/api/engagements/{engagement}/periods/current/book-balance",
        json={"amount": book, "recorded_by": "Asha Made-up"},
    )
    client.put(
        f"/api/engagements/{engagement}/settings",
        json={"book_tolerance": "1.00", "recorded_by": "Asha Made-up"},
    )

    assert by_code(get(client, engagement, "checks")["years"][0])["C3"]["result"] == result


@pytest.mark.parametrize(
    ("book", "result"), [("100.00", "passed"), ("100.01", "failed"), ("99.99", "failed")]
)
def test_the_standard_difference_allows_nothing(
    client: TestClient,  # noqa: F811
    book: str,
    result: str,
) -> None:
    engagement = loaded(client, [full(Amount=100)], [customer("C001")])
    client.put(
        f"/api/engagements/{engagement}/periods/current/book-balance",
        json={"amount": book, "recorded_by": "Asha Made-up"},
    )

    assert by_code(get(client, engagement, "checks")["years"][0])["C3"]["result"] == result


def test_the_allowed_difference_can_be_changed(client: TestClient) -> None:  # noqa: F811
    engagement = loaded(client, [full(Amount=100)], [customer("C001")])
    base = f"/api/engagements/{engagement}"
    client.put(
        f"{base}/periods/current/book-balance",
        json={"amount": "100.50", "recorded_by": "Asha Made-up"},
    )
    client.put(f"{base}/settings", json={"book_tolerance": "0", "recorded_by": "Asha Made-up"})

    strict = by_code(get(client, engagement, "checks")["years"][0])

    assert strict["C3"]["result"] == "failed"
    assert strict["C1"]["result"] == "passed"


def test_without_a_book_balance_it_is_not_checked(client: TestClient) -> None:  # noqa: F811
    engagement = loaded(client, [full()], [customer("C001")])

    current = get(client, engagement, "checks")["years"][0]

    assert by_code(current)["C3"]["result"] == "not_checked"
    assert current["book_comparison"]["positive_minus_book"] is None


def test_a_view_that_loses_a_bill_is_caught(
    client: TestClient,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    engagement = loaded(client, [full(Amount=100), full(Amount=50)], [customer("C001")])
    real = load_years

    def lose_one(*args: Any) -> Any:
        years = real(*args)
        del years[0].entries[0]
        return years

    monkeypatch.setattr(check_service, "load_years", lose_one)

    checks = by_code(get(client, engagement, "checks")["years"][0])

    assert checks["C2"]["result"] == "failed"
    assert checks["C5"]["result"] == "failed"


def test_comparison_helpers() -> None:
    assert agree("C1", "t", Decimal("1.00"), Decimal("1.01"), 1).result == "failed"
    assert agree("C1", "t", Decimal(0), Decimal(0), 0).result == "not_checked"
    assert book_check(Decimal(5), None, Decimal(1), 3).result == "not_checked"


def test_unknown_engagement_and_empty_engagement(client: TestClient) -> None:  # noqa: F811
    for what in ("exceptions", "checks", "statutory-ageing"):
        assert client.get(f"/api/engagements/{uuid.uuid4()}/{what}").status_code == 404
    engagement = make(client)["id"]
    assert get(client, engagement, "exceptions")["total"] == 0
    assert all(
        c["result"] == "not_checked"
        for y in get(client, engagement, "checks")["years"]
        for c in y["checks"]
    )
