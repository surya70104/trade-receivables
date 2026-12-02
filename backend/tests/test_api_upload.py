"""The APIs against the test database, logged in as the limited app role. Every change is
rolled back after each test."""

from __future__ import annotations

import uuid
from collections.abc import Iterator
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Connection, text
from sqlalchemy.orm import Session

from oak_receivables.api.deps import get_session
from oak_receivables.config import Settings
from oak_receivables.main import create_app
from oak_receivables.services import uploads
from tests.excel import bill, workbook


@pytest.fixture
def client(app_connection: Connection) -> Iterator[TestClient]:
    app = create_app(Settings())

    def session() -> Iterator[Session]:
        # A commit in a route releases a savepoint; the outer transaction is rolled back.
        with Session(app_connection, join_transaction_mode="create_savepoint") as opened:
            yield opened

    app.dependency_overrides[get_session] = session
    with TestClient(app) as test_client:
        yield test_client


def make(client: TestClient, **changes: Any) -> dict[str, Any]:
    body = {
        "reference": f"TEST-{uuid.uuid4()}",
        "client_name": "Made-up Client",
        "current_reporting_date": "2026-03-31",
        "prior_reporting_date": "2025-03-31",
        **changes,
    }
    response = client.post("/api/engagements", json=body)
    assert response.status_code == 201, response.text
    created: dict[str, Any] = response.json()
    return created


def send(client: TestClient, engagement: str, data: bytes, name: str = "bills.xlsx") -> Any:
    return client.post(
        f"/api/engagements/{engagement}/uploads",
        files={"file": (name, data, "application/octet-stream")},
    )


def saved(connection: Connection, engagement: str) -> tuple[int, int, int]:
    counts = [
        connection.execute(
            text(f"SELECT count(*) FROM {table} WHERE engagement_id = :id"),  # noqa: S608
            {"id": engagement},
        ).scalar_one()
        for table in ("upload", "party", "bill")
    ]
    return counts[0], counts[1], counts[2]


def test_engagement_with_both_years(client: TestClient) -> None:
    created = make(client)

    fetched = client.get(f"/api/engagements/{created['id']}").json()

    assert fetched == {**created, "locked": False, "uploaded_file_name": None}
    assert [p["kind"] for p in fetched["periods"]] == ["current", "prior"]
    assert created["id"] in [e["id"] for e in client.get("/api/engagements").json()]


def test_engagement_rules(client: TestClient) -> None:
    first = make(client, prior_reporting_date=None)
    again = client.post(
        "/api/engagements",
        json={
            "reference": first["reference"],
            "client_name": "X",
            "current_reporting_date": "2026-03-31",
        },
    )
    backwards = client.post(
        "/api/engagements",
        json={
            "reference": "TEST-backwards",
            "client_name": "X",
            "current_reporting_date": "2026-03-31",
            "prior_reporting_date": "2026-03-31",
        },
    )

    assert [p["kind"] for p in first["periods"]] == ["current"]
    assert (again.status_code, backwards.status_code) == (409, 422)
    assert client.get(f"/api/engagements/{uuid.uuid4()}").status_code == 404


def test_book_balance_is_exact_and_can_be_changed(client: TestClient) -> None:
    engagement = make(client)["id"]
    url = f"/api/engagements/{engagement}/periods/current/book-balance"

    client.put(url, json={"amount": "100", "recorded_by": "Asha Made-up"})
    response = client.put(
        url, json={"amount": "9999999999999999.99", "recorded_by": "Asha Made-up"}
    )

    assert response.json()["periods"][0]["book_balance"] == "9999999999999999.99"
    assert response.json()["periods"][1]["book_balance"] is None


@pytest.mark.parametrize("amount", [100.5, 100, "1.005", "1,000", "", None])
def test_inexact_book_balances_are_refused(client: TestClient, amount: object) -> None:
    engagement = make(client)["id"]
    url = f"/api/engagements/{engagement}/periods/current/book-balance"

    assert (
        client.put(url, json={"amount": amount, "recorded_by": "Asha Made-up"}).status_code == 422
    )


def test_upload_saves_everything_and_reports_it(
    client: TestClient, app_connection: Connection
) -> None:
    engagement = make(client)["id"]
    data = workbook(
        [
            bill(Amount=0.1),
            bill(Amount=0.2, Bill_date=None),
            bill(Amount="9999999999999999.99", Customer_code="NOBODY"),
            bill(Period="prior", Amount=-50),
        ]
    )

    response = send(client, engagement, data, name="C:\\private\\folder\\bills.XLSX")

    assert response.status_code == 201, response.text
    result = response.json()
    assert result["file_name"] == "bills.XLSX"
    assert (result["bills"], result["customers"]) == (4, 1)
    assert (result["bills_not_in_customer_list"], result["undated_bills"]) == (1, 1)
    assert result["totals"] == [
        {"kind": "current", "bills": 3, "amount": "10000000000000000.29"},
        {"kind": "prior", "bills": 1, "amount": "-50.00"},
    ]
    assert saved(app_connection, engagement) == (1, 1, 4)

    page = client.get(f"/api/engagements/{engagement}/bills").json()
    assert page["total"] == 3
    assert [b["amount"] for b in page["bills"]] == ["0.10", "0.20", "9999999999999999.99"]
    unknown = page["bills"][2]
    assert (unknown["party_code"], unknown["party_name"], unknown["in_customer_list"]) == (
        "NOBODY",
        None,
        False,
    )
    assert page["bills"][0]["party_name"] == "Made-up Traders"
    one = client.get(f"/api/engagements/{engagement}/bills?limit=1&offset=1").json()
    assert (one["total"], [b["amount"] for b in one["bills"]]) == (3, ["0.20"])
    prior = client.get(f"/api/engagements/{engagement}/bills?period=prior").json()
    assert [b["amount"] for b in prior["bills"]] == ["-50.00"]


def test_one_bad_row_saves_nothing(client: TestClient, app_connection: Connection) -> None:
    engagement = make(client)["id"]

    response = send(client, engagement, workbook([bill(), bill(Amount=1.005)]))

    assert response.status_code == 422
    assert response.json()["problem_count"] == 1
    assert response.json()["problems"][0]["row"] == 3
    assert saved(app_connection, engagement) == (0, 0, 0)


def test_prior_rows_need_a_prior_year(client: TestClient, app_connection: Connection) -> None:
    engagement = make(client, prior_reporting_date=None)["id"]

    response = send(client, engagement, workbook([bill(), bill(Period="prior")]))

    assert response.status_code == 422
    message = response.json()["problems"][0]["message"]
    assert "no prior year" in message and "Add a previous year-end" in message
    assert saved(app_connection, engagement) == (0, 0, 0)


def test_a_second_upload_is_refused(client: TestClient, app_connection: Connection) -> None:
    engagement = make(client)["id"]
    assert send(client, engagement, workbook()).status_code == 201

    response = send(client, engagement, workbook([bill(), bill()]))

    assert response.status_code == 409
    assert saved(app_connection, engagement) == (1, 1, 1)


def test_a_refused_file_can_be_corrected_and_sent_again(client: TestClient) -> None:
    engagement = make(client)["id"]
    assert send(client, engagement, workbook([bill(Amount="x")])).status_code == 422

    assert send(client, engagement, workbook()).status_code == 201


def test_two_engagements_may_use_the_same_customer_codes(client: TestClient) -> None:
    for _ in range(2):
        assert send(client, make(client)["id"], workbook()).status_code == 201


@pytest.mark.parametrize("name", ["bills.xlsm", "bills.xls", "bills.csv", "bills"])
def test_only_xlsx_names_are_accepted(client: TestClient, name: str) -> None:
    response = send(client, make(client)["id"], workbook(), name=name)

    assert response.status_code == 422
    assert "Only .xlsx" in response.json()["problems"][0]["message"]


def test_a_failure_while_saving_keeps_nothing(
    client: TestClient, app_connection: Connection, monkeypatch: pytest.MonkeyPatch
) -> None:
    engagement = make(client)["id"]

    def fail(*_: object) -> None:
        raise RuntimeError("simulated failure while saving bills")

    # insert(Bill) runs after the upload record and the customers have been written.
    monkeypatch.setattr(uploads, "insert", fail)

    with pytest.raises(RuntimeError):
        send(client, engagement, workbook())

    assert saved(app_connection, engagement) == (0, 0, 0)


def test_unknown_engagement_upload(client: TestClient) -> None:
    assert send(client, str(uuid.uuid4()), workbook()).status_code == 404
