"""Saved responses to exception flags, against the test database as the app role."""

from __future__ import annotations

import uuid
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Connection, text
from sqlalchemy.exc import IntegrityError, ProgrammingError

from tests.excel import bill
from tests.test_api_operational import get
from tests.test_api_statutory import customer, full, loaded
from tests.test_api_upload import client, make  # noqa: F401  (client is a fixture)


def one_credit(client: TestClient) -> tuple[str, str]:  # noqa: F811
    """An engagement with one bill whose only flag is E03. Returns (engagement, bill)."""
    engagement = loaded(client, [full(Amount=-5)], [customer("C001")])
    item = get(client, engagement, "exceptions")["exceptions"][0]
    assert item["code"] == "E03"
    return engagement, item["bill_id"]


def respond(
    client: TestClient,  # noqa: F811
    engagement: str,
    the_bill: str,
    **changes: Any,
) -> Any:
    body = {
        "bill_id": the_bill,
        "code": "E03",
        "status": "follow_up",
        "note": "Ask the client",
        "recorded_by": "Asha Made-up",
    }
    return client.post(
        f"/api/engagements/{engagement}/exception-responses", json={**body, **changes}
    )


def test_no_response_at_first(client: TestClient) -> None:  # noqa: F811
    engagement, _ = one_credit(client)

    item = get(client, engagement, "exceptions")["exceptions"][0]

    assert (item["response"], item["response_count"]) == (None, 0)


def test_a_changed_response_is_added_and_history_kept(client: TestClient) -> None:  # noqa: F811
    engagement, bill_id = one_credit(client)

    first = respond(client, engagement, bill_id, note="  Ask the client  ")
    second = respond(client, engagement, bill_id, status="reviewed", note="Advance: seen")

    assert (first.status_code, second.status_code) == (201, 201)
    assert [r["note"] for r in second.json()["responses"]] == ["Advance: seen", "Ask the client"]
    item = get(client, engagement, "exceptions")["exceptions"][0]
    assert (item["response"]["status"], item["response"]["note"]) == ("reviewed", "Advance: seen")
    assert item["response_count"] == 2
    assert item["response"]["created_at"]
    saved = get(client, engagement, f"exception-responses?bill_id={bill_id}&code=E03")
    assert saved == second.json()


def test_a_response_changes_nothing_else(client: TestClient) -> None:  # noqa: F811
    engagement, bill_id = one_credit(client)
    views = ("checks", "statutory-ageing", "operational-ageing", "party-summary", "bills")
    before = {v: get(client, engagement, v) for v in views}
    counts = get(client, engagement, "exceptions")["counts"]

    respond(client, engagement, bill_id, status="reviewed")

    assert {v: get(client, engagement, v) for v in views} == before
    after = get(client, engagement, "exceptions")
    assert after["counts"] == counts and after["total"] == 1


def test_a_response_belongs_to_one_flag_only(client: TestClient) -> None:  # noqa: F811
    engagement = loaded(client, [bill(Amount=-5)], [customer("C001")])
    items = get(client, engagement, "exceptions")["exceptions"]
    by_code = {i["code"]: i["bill_id"] for i in items}

    respond(client, engagement, by_code["E03"])

    saved = {i["code"]: i["response"] for i in get(client, engagement, "exceptions")["exceptions"]}
    assert saved["E03"] is not None
    assert all(response is None for code, response in saved.items() if code != "E03")


@pytest.mark.parametrize(
    "changes",
    [
        {"note": ""},
        {"note": "   "},
        {"note": "x" * 2001},
        {"note": "a\x00b"},
        {"note": 5},
        {"status": "closed"},
        {"status": None},
        {"code": "E09"},
        {"bill_id": "not-an-id"},
        {"who": "me"},
    ],
)
def test_bad_responses_are_refused(client: TestClient, changes: dict[str, Any]) -> None:  # noqa: F811
    engagement, bill_id = one_credit(client)

    assert respond(client, engagement, bill_id, **changes).status_code == 422
    assert get(client, engagement, "exceptions")["exceptions"][0]["response_count"] == 0


def test_a_flag_the_bill_does_not_have_is_refused(client: TestClient) -> None:  # noqa: F811
    engagement, bill_id = one_credit(client)

    response = respond(client, engagement, bill_id, code="E01")

    assert response.status_code == 409


def test_one_engagement_cannot_reach_anothers_bill(client: TestClient) -> None:  # noqa: F811
    mine, _ = one_credit(client)
    _, their_bill = one_credit(client)

    wrote = respond(client, mine, their_bill)
    read = client.get(f"/api/engagements/{mine}/exception-responses?bill_id={their_bill}&code=E03")

    assert (wrote.status_code, read.status_code) == (404, 404)
    assert respond(client, str(uuid.uuid4()), their_bill).status_code == 404
    assert make(client)["id"]


@pytest.mark.parametrize(
    "statement",
    ["UPDATE exception_response SET note = 'x'", "DELETE FROM exception_response"],
)
def test_the_app_role_cannot_rewrite_history(app_connection: Connection, statement: str) -> None:
    with pytest.raises(ProgrammingError) as caught:
        app_connection.execute(text(statement))

    assert getattr(caught.value.orig, "sqlstate", None) == "42501"


def test_the_database_refuses_a_response_without_a_bill(owner_connection: Connection) -> None:
    with pytest.raises(IntegrityError, match="fk_exception_response_bill"):
        owner_connection.execute(
            text(
                "INSERT INTO exception_response (bill_id, code, status, note) "
                "VALUES (:bill, 'E03', 'reviewed', 'x')"
            ),
            {"bill": uuid.uuid4()},
        )
