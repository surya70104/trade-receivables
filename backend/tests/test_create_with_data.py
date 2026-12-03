"""Creating an engagement with its book balances and bills in one step: all or nothing."""

from __future__ import annotations

import uuid
from typing import Any

from fastapi.testclient import TestClient
from sqlalchemy import Connection, text

from tests.excel import bill, workbook
from tests.test_api_upload import client  # noqa: F401  (client is a fixture)


def create(client: TestClient, reference: str, data: bytes | None = None, **fields: str) -> Any:  # noqa: F811
    form = {
        "reference": reference,
        "client_name": "Made-up Client",
        "current_reporting_date": "2026-03-31",
        "prior_reporting_date": "2025-03-31",
        "current_book_balance": "100.50",
        "prior_book_balance": "40.00",
        "recorded_by": "Asha Made-up",
        **fields,
    }
    files = {"file": ("bills.xlsx", data, "application/octet-stream")} if data else None
    return client.post("/api/engagements/with-data", data=form, files=files)


def count(connection: Connection, reference: str) -> int:
    return int(
        connection.execute(
            text("SELECT count(*) FROM engagement WHERE reference = :r"), {"r": reference}
        ).scalar_one()
    )


def test_everything_is_saved_together_with_the_typed_name(
    client: TestClient,  # noqa: F811
    app_connection: Connection,
) -> None:
    reference = f"ONE-{uuid.uuid4()}"

    response = create(client, reference, workbook([bill(Amount=100.5)]))

    assert response.status_code == 201, response.text
    made = response.json()
    assert {p["kind"]: p["book_balance"] for p in made["periods"]} == {
        "current": "100.50",
        "prior": "40.00",
    }
    page = client.get(f"/api/engagements/{made['id']}/bills").json()
    assert page["total"] == 1
    assert client.get(f"/api/engagements/{made['id']}").json()["uploaded_file_name"] == "bills.xlsx"
    history = client.get(f"/api/engagements/{made['id']}/history").json()
    assert {row["recorded_by"] for row in history["book_balances"]} == {"Asha Made-up"}


def test_the_balances_and_the_file_are_both_optional(client: TestClient) -> None:  # noqa: F811
    response = create(
        client,
        f"ONE-{uuid.uuid4()}",
        current_book_balance="",
        prior_book_balance="",
    )

    assert response.status_code == 201, response.text
    assert [p["book_balance"] for p in response.json()["periods"]] == [None, None]
    assert (
        client.get(f"/api/engagements/{response.json()['id']}").json()["uploaded_file_name"] is None
    )


def test_one_bad_row_creates_nothing_at_all(
    client: TestClient,  # noqa: F811
    app_connection: Connection,
) -> None:
    reference = f"ONE-{uuid.uuid4()}"

    response = create(client, reference, workbook([bill(), bill(Amount=1.005)]))

    assert response.status_code == 422
    assert response.json()["problem_count"] == 1
    assert count(app_connection, reference) == 0


def test_a_bad_balance_creates_nothing_at_all(
    client: TestClient,  # noqa: F811
    app_connection: Connection,
) -> None:
    reference = f"ONE-{uuid.uuid4()}"

    response = create(client, reference, current_book_balance="1.005")

    assert response.status_code in (400, 422)
    assert count(app_connection, reference) == 0


def test_a_prior_balance_needs_a_prior_year(
    client: TestClient,  # noqa: F811
    app_connection: Connection,
) -> None:
    reference = f"ONE-{uuid.uuid4()}"

    response = create(client, reference, prior_reporting_date="")

    assert response.status_code in (400, 422)
    assert count(app_connection, reference) == 0


def test_a_balance_needs_a_name(client: TestClient, app_connection: Connection) -> None:  # noqa: F811
    reference = f"ONE-{uuid.uuid4()}"

    response = create(client, reference, recorded_by=" ")

    assert response.status_code in (400, 422)
    assert count(app_connection, reference) == 0


def test_a_refusal_is_in_plain_words(client: TestClient) -> None:  # noqa: F811
    response = create(
        client,
        f"ONE-{uuid.uuid4()}",
        current_reporting_date="2025-03-31",
        prior_reporting_date="2026-03-31",
    )

    assert response.status_code == 400
    message = response.json()["detail"]
    assert message == "Nothing was saved. The prior year must end before the current year."
    assert "pydantic" not in message and "input_value" not in message


def test_the_year_ends_must_be_at_least_one_year_apart(
    client: TestClient,  # noqa: F811
    app_connection: Connection,
) -> None:
    reference = f"ONE-{uuid.uuid4()}"

    response = create(
        client,
        reference,
        current_reporting_date="2026-03-31",
        prior_reporting_date="2026-03-30",
    )

    assert response.status_code == 400
    assert response.json()["detail"] == (
        "Nothing was saved. The previous year-end must be at least one year before "
        "the current year-end."
    )
    assert count(app_connection, reference) == 0
    exactly_a_year = create(
        client,
        reference,
        current_reporting_date="2026-03-31",
        prior_reporting_date="2025-03-31",
        current_book_balance="",
        prior_book_balance="",
    )
    assert exactly_a_year.status_code == 201, exactly_a_year.text


def test_a_year_end_that_has_not_happened_yet_is_refused(
    client: TestClient,  # noqa: F811
    app_connection: Connection,
) -> None:
    reference = f"ONE-{uuid.uuid4()}"

    response = create(
        client,
        reference,
        current_reporting_date="2100-03-31",
        prior_reporting_date="2099-03-31",
    )

    assert response.status_code == 400
    assert "has not happened yet" in response.json()["detail"]
    assert count(app_connection, reference) == 0


def test_a_not_trade_bill_is_flagged_and_its_nature_is_shown(client: TestClient) -> None:  # noqa: F811
    rows = [
        bill(Amount=500, Nature="Goods", Description="Machinery"),
        bill(Amount=200, Bill_number="FD-1", Nature="Not trade", Description="FD interest"),
    ]
    made = create(client, f"ONE-{uuid.uuid4()}", workbook(rows), prior_book_balance="")
    engagement = made.json()["id"]

    bills = client.get(f"/api/engagements/{engagement}/bills").json()["bills"]
    flags = client.get(f"/api/engagements/{engagement}/exceptions?code=E11").json()

    assert sorted((b["nature"], b["description"]) for b in bills) == [
        ("goods", "Machinery"),
        ("not_trade", "FD interest"),
    ]
    assert [(f["code"], f["bill_number"]) for f in flags["exceptions"]] == [("E11", "FD-1")]
    assert "FD interest" in flags["exceptions"][0]["message"]
    assert flags["counts"]["E11"] == 1

    answer = client.post(
        f"/api/engagements/{engagement}/exception-responses",
        json={
            "bill_id": flags["exceptions"][0]["bill_id"],
            "code": "E11",
            "status": "reviewed",
            "note": "Interest on a fixed deposit. Removed from the next file.",
            "recorded_by": "Asha Made-up",
        },
    )
    assert answer.status_code == 201, answer.text


def test_the_client_address_and_type_of_audit_are_kept_and_printed(
    client: TestClient,  # noqa: F811
) -> None:
    made = create(
        client,
        f"ONE-{uuid.uuid4()}",
        client_address="12 Made-up Road, Test Nagar",
        audit_type="statutory",
    )

    assert made.status_code == 201, made.text
    engagement = made.json()["id"]
    shown = client.get(f"/api/engagements/{engagement}").json()
    assert (shown["client_address"], shown["audit_type"]) == (
        "12 Made-up Road, Test Nagar",
        "statutory",
    )
    from tests.test_api_paper import pdf_text

    printed = " ".join(
        pdf_text(client.get(f"/api/engagements/{engagement}/paper/pdf").content).split()
    )
    assert "Client address: 12 Made-up Road, Test Nagar" in printed
    assert "Type of audit: Statutory audit" in printed


def test_an_unknown_type_of_audit_is_refused(
    client: TestClient,  # noqa: F811
    app_connection: Connection,
) -> None:
    reference = f"ONE-{uuid.uuid4()}"

    response = create(client, reference, audit_type="friendly")

    assert response.status_code == 400
    assert response.json()["detail"].startswith("Nothing was saved. Type of audit:")
    assert count(app_connection, reference) == 0
