"""The new upload fields and Schedule III tables against the test database."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Any

import pytest
from fastapi.testclient import TestClient

from tests.excel import bill, workbook
from tests.test_api_operational import get
from tests.test_api_upload import client, make, send  # noqa: F401  (client is a fixture)


def full(**changes: Any) -> dict[str, Any]:
    """A bill with every audit field given."""
    base: dict[str, Any] = {
        "Due date": date(2025, 5, 15),
        "Current or non-current": "current",
        "Unbilled": "No",
        "Disputed": "no",
        "Credit quality": "Good",
        "Secured": "No",
    }
    return {**base, **bill(**changes)}


def customer(code: str, **changes: Any) -> dict[str, Any]:
    base = {
        "Customer code": code,
        "Customer name": f"Name {code}",
        "Classification": "Trade",
        "Director related": "No",
    }
    return {**base, **{k.replace("_", " "): v for k, v in changes.items()}}


def loaded(
    client: TestClient,  # noqa: F811
    bills: list[dict[str, Any]],
    customers: list[dict[str, Any]],
) -> str:
    engagement: str = make(client)["id"]
    response = send(client, engagement, workbook(bills, customers))
    assert response.status_code == 201, response.text
    return engagement


def test_new_fields_are_saved_as_given(client: TestClient) -> None:  # noqa: F811
    engagement = loaded(
        client,
        [
            full(
                Bill_number="1",
                **{
                    "Due date": None,
                    "No due date agreed": True,
                    "Transaction date": "2025-04-01",
                    "Current or non-current": "NON-CURRENT",
                    "Credit quality": "Significant increase in credit risk",
                    "Disputed": "YES",
                    "Secured": False,
                },
            ),
            bill(Bill_number="2"),
        ],
        [customer("C001")],
    )

    first, second = get(client, engagement, "bills")["bills"]

    assert (first["due_date"], first["no_due_date_agreed"], first["transaction_date"]) == (
        None,
        True,
        "2025-04-01",
    )
    assert (first["current_status"], first["credit_quality"]) == (
        "non_current",
        "significant_increase",
    )
    assert (first["disputed"], first["secured"], first["unbilled"]) == (True, False, False)
    for field in (
        "due_date",
        "no_due_date_agreed",
        "transaction_date",
        "current_status",
        "unbilled",
        "disputed",
        "credit_quality",
        "secured",
    ):
        assert second[field] is None, field


@pytest.mark.parametrize(
    ("column", "value"),
    [
        ("Due date", "15-05-2025"),
        ("No due date agreed", "maybe"),
        ("Transaction date", "yesterday"),
        ("Current or non-current", "noncurrent"),
        ("Unbilled", "Y"),
        ("Disputed", 1),
        ("Credit quality", "bad"),
        ("Secured", "partly"),
    ],
)
def test_unreadable_audit_values_refuse_the_file(
    client: TestClient,  # noqa: F811
    column: str,
    value: object,
) -> None:
    engagement = make(client)["id"]

    response = send(client, engagement, workbook([{**full(), column: value}], [customer("C001")]))

    assert response.status_code == 422
    assert response.json()["problems"][0]["column"] == column


def test_complete_data(client: TestClient) -> None:  # noqa: F811
    engagement = loaded(
        client,
        [
            full(Amount=100, Bill_number="1"),
            full(
                Amount=50, Bill_number="2", Disputed="Yes", **{"Credit quality": "credit impaired"}
            ),
            full(Amount=7, Bill_number="3", **{"Current or non-current": "non-current"}),
            full(Amount=-20, Bill_number="4"),
            full(Amount=30, Bill_number="5", Unbilled="Yes", Bill_date=None, **{"Due date": None}),
        ],
        [customer("C001", Director_related="Yes")],
    )

    result = get(client, engagement, "statutory-ageing")

    year = result["years"][0]
    assert result["status"].startswith("Provisional")
    assert year["information_complete"] is True
    assert year["missing_information"] == []
    assert "Still provisional" in year["disclosure_status"]
    tables = {t["key"]: t for t in year["tables"]}
    assert [tables[k]["total"]["amount"] for k in ("current", "non_current", "not_given")] == [
        "180.00",
        "7.00",
        "0.00",
    ]
    rows = {r["key"]: r for r in tables["current"]["rows"]}
    assert rows["undisputed_good"]["cells"]["months_6_to_1_year"]["amount"] == "100.00"
    assert rows["undisputed_good"]["cells"]["unbilled"]["amount"] == "30.00"
    assert rows["disputed_impaired"]["total"]["amount"] == "50.00"
    assert year["total_in_tables"] == {"bills": 4, "amount": "187.00"}
    assert year["credit_balances_outside_tables"] == {"bills": 1, "amount": "-20.00"}
    assert year["net_of_all_bills"] == "167.00"
    assert year["sub_classification"]["good_unsecured"]["amount"] == "137.00"
    assert year["sub_classification"]["impaired"]["amount"] == "50.00"
    assert year["director_related"]["yes"]["amount"] == "187.00"
    for table in year["tables"]:
        by_rows = sum(Decimal(r["total"]["amount"]) for r in table["rows"])
        by_columns = sum(Decimal(c["amount"]) for c in table["column_totals"].values())
        assert by_rows == by_columns == Decimal(table["total"]["amount"])


def test_missing_information_is_never_filled_in(client: TestClient) -> None:  # noqa: F811
    engagement = loaded(
        client, [bill(Amount=10), bill(Amount=5, Customer_code="ghost")], [customer("C001")]
    )

    year = get(client, engagement, "statutory-ageing")["years"][0]

    assert year["information_complete"] is False
    assert year["disclosure_status"].startswith("Not ready")
    tables = {t["key"]: t for t in year["tables"]}
    assert tables["not_given"]["total"]["amount"] == "15.00"
    assert tables["current"]["total"]["amount"] == "0.00"
    row = {r["key"]: r for r in tables["not_given"]["rows"]}["not_given"]
    assert row["cells"]["unbilled_not_given"]["amount"] == "15.00"
    assert year["sub_classification"]["quality_not_given"]["amount"] == "15.00"
    assert year["director_related"]["not_given"]["amount"] == "5.00"
    text = " | ".join(year["missing_information"])
    for expected in ("unbilled status", "credit quality", "current or non-current", "director"):
        assert expected in text
