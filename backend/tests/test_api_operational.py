"""Settings and operational ageing against the test database, as the app role."""

from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal
from typing import Any

import pytest
from fastapi.testclient import TestClient

from tests.excel import bill, workbook
from tests.test_api_upload import client, make, send  # noqa: F401  (client is a fixture)


def customers(*codes: str) -> list[dict[str, Any]]:
    return [{"Customer code": code, "Customer name": f"Name {code}"} for code in codes]


def loaded(client: TestClient, bills: list[dict[str, Any]], known: tuple[str, ...]) -> str:  # noqa: F811
    engagement: str = make(client)["id"]
    response = send(client, engagement, workbook(bills, customers(*known)))
    assert response.status_code == 201, response.text
    return engagement


def get(client: TestClient, engagement: str, what: str) -> dict[str, Any]:  # noqa: F811
    response = client.get(f"/api/engagements/{engagement}/{what}")
    assert response.status_code == 200, response.text
    result: dict[str, Any] = response.json()
    return result


def test_operational_ageing_totals(client: TestClient) -> None:  # noqa: F811
    engagement = loaded(
        client,
        [
            bill(Customer_code="A", Bill_date=date(2026, 3, 1), Amount=10),
            bill(Customer_code="A", Bill_date=date(2025, 4, 15), Amount=20),
            bill(Customer_code="A", Bill_date=None, Amount=3),
            bill(Customer_code="B", Bill_date=date(2026, 3, 31), Amount=-4),
            bill(Customer_code="B", Bill_date=date(2026, 4, 2), Amount=1),
            bill(Customer_code="ghost", Bill_date=date(2020, 1, 1), Amount=100),
            bill(Customer_code="A", Bill_date=date(2025, 3, 1), Amount=7, Period="prior"),
        ],
        ("A", "B"),
    )

    result = get(client, engagement, "operational-ageing")

    assert result["status"].startswith("Provisional")
    current, prior = result["years"]
    amounts = {k: v["amount"] for k, v in current["totals"].items() if v["bills"]}
    assert amounts == {
        "days_to_30": "6.00",
        "days_to_365": "20.00",
        "over_3_years": "100.00",
        "undated": "3.00",
        "after_year_end": "1.00",
    }
    assert current["total"] == {"bills": 6, "amount": "130.00"}
    assert [c["party_code"] for c in current["customers"]] == ["ghost", "A", "B"]
    assert current["customers"][0]["in_customer_list"] is False
    for row in current["customers"]:
        added = sum(Decimal(c["amount"]) for c in row["cells"].values())
        assert added == Decimal(row["total"]["amount"])
    assert prior["total"] == {"bills": 1, "amount": "7.00"}
    assert prior["totals"]["days_to_30"]["amount"] == "7.00"

    page = get(client, engagement, "operational-ageing?limit=1&offset=1")["years"][0]
    assert (page["total_customers"], page["total"]) == (3, current["total"])
    assert [c["party_code"] for c in page["customers"]] == ["A"]


def test_day_limits_can_be_changed_and_reset(client: TestClient) -> None:  # noqa: F811
    engagement = loaded(client, [bill(Bill_date=date(2026, 2, 15), Amount=5)], ("C001",))
    url = f"/api/engagements/{engagement}/settings"
    assert get(client, engagement, "settings")["operational_day_limits"] == [30, 60, 90, 180, 365]
    assert get(client, engagement, "settings")["book_tolerance"] == "0.00"

    changed = client.put(
        url,
        json={
            "operational_day_limits": [45, 365],
            "book_tolerance": "0",
            "recorded_by": "Asha Made-up",
        },
    )

    assert changed.status_code == 200
    assert changed.json()["book_tolerance"] == "0.00"
    ageing = get(client, engagement, "operational-ageing")
    assert ageing["columns"][0]["label"] == "0-45 days"
    assert ageing["years"][0]["totals"]["days_to_45"]["amount"] == "5.00"
    reset = client.put(url, json={"recorded_by": "Asha Made-up"}).json()
    assert (reset["operational_day_limits"], reset["book_tolerance"]) == (
        [30, 60, 90, 180, 365],
        "0.00",
    )


@pytest.mark.parametrize(
    "body",
    [
        {"operational_day_limits": [60, 30]},
        {"operational_day_limits": [730]},
        {"operational_day_limits": [30.5]},
        {"book_tolerance": "-1"},
        {"book_tolerance": 1},
        {"book_tolerance": "0.001"},
        {"unknown": 1},
    ],
)
def test_bad_settings_are_refused(client: TestClient, body: dict[str, Any]) -> None:  # noqa: F811
    engagement = make(client)["id"]

    assert client.put(f"/api/engagements/{engagement}/settings", json=body).status_code == 422


def test_unknown_engagement(client: TestClient) -> None:  # noqa: F811
    missing = uuid.uuid4()

    for what in ("settings", "operational-ageing"):
        assert client.get(f"/api/engagements/{missing}/{what}").status_code == 404
