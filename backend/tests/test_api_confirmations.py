"""SA 505 confirmations through the API, against the test database as the app role."""

from __future__ import annotations

import uuid
from datetime import date, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Connection, text
from sqlalchemy.exc import IntegrityError, ProgrammingError

from tests.test_api_operational import get
from tests.test_api_statutory import customer, full, loaded
from tests.test_api_upload import client  # noqa: F401  (client is a fixture)

TODAY = date.today().isoformat()


def three(client: TestClient) -> str:  # noqa: F811
    """C001 owes 400.00, X999 (not in the customer list) 100.00, C002 is in credit. C003
    has a previous-year bill only."""
    return loaded(
        client,
        [
            full(Amount=500, Bill_number="A"),
            full(Amount=-100, Bill_number="B"),
            full(Customer_code="X999", Amount=100, Bill_number="C"),
            full(Customer_code="C002", Amount=-50, Bill_number="D"),
            full(Customer_code="C003", Amount=70, Bill_number="E", Period="prior"),
        ],
        [customer("C001"), customer("C002"), customer("C003")],
    )


def page(client: TestClient, engagement: str, query: str = "") -> Any:  # noqa: F811
    return get(client, engagement, f"confirmations{query}")


def choose(client: TestClient, engagement: str, code: str = "C001") -> Any:  # noqa: F811
    return client.post(
        f"/api/engagements/{engagement}/confirmations",
        json={
            "party_code": code,
            "selection_reason": "Largest balance",
            "selection_method": "Picked by value",
            "recorded_by": "Asha Made-up",
        },
    )


def chosen(client: TestClient, code: str = "C001") -> tuple[str, str]:  # noqa: F811
    engagement = three(client)
    response = choose(client, engagement, code)
    assert response.status_code == 201, response.text
    return engagement, response.json()["id"]


def record(client: TestClient, engagement: str, item: str, **body: Any) -> Any:  # noqa: F811
    return client.post(
        f"/api/engagements/{engagement}/confirmations/{item}/entries",
        json={"happened_on": TODAY, "note": "Made-up note", "recorded_by": "Asha Made-up", **body},
    )


def send(client: TestClient, engagement: str, item: str, **changes: Any) -> Any:  # noqa: F811
    body = {
        "action": "sent",
        "reply_necessary": False,
        "control_confirmed": True,
        "request_type": "positive",
    }
    return record(client, engagement, item, **{**body, **changes})


def test_the_list_is_the_current_years_customers_in_summary_order(
    client: TestClient,  # noqa: F811
) -> None:
    engagement = three(client)

    result = page(client, engagement)

    assert [c["party_code"] for c in result["customers"]] == ["C001", "X999", "C002"]
    assert result["reporting_date"] == "2026-03-31"
    first = result["customers"][0]
    assert (first["bills"], first["positive"], first["credit"], first["net"]) == (
        2,
        "500.00",
        "-100.00",
        "400.00",
    )
    assert first["confirmation"] is None
    assert result["customers"][1]["in_customer_list"] is False
    assert result["summary"] == {
        "customers": 3,
        "chosen": 0,
        "needs_work": 0,
        "by_status": {},
        "chosen_positive_net": "0.00",
        "positive_net_total": "500.00",
        "chosen_percent": None,
    }
    assert result["status"].startswith("provisional")


def test_choosing_keeps_the_net_balance_and_shows_coverage(client: TestClient) -> None:  # noqa: F811
    engagement, _ = chosen(client)

    result = page(client, engagement, "?show=selected")

    assert [c["party_code"] for c in result["customers"]] == ["C001"]
    confirmation = result["customers"][0]["confirmation"]
    assert (confirmation["book_amount"], confirmation["status"]) == ("400.00", "selected")
    summary = result["summary"]
    assert (summary["chosen"], summary["chosen_positive_net"], summary["chosen_percent"]) == (
        1,
        "400.00",
        "80.00",
    )


def test_a_customer_not_in_the_list_or_in_credit_can_be_chosen(
    client: TestClient,  # noqa: F811
) -> None:
    engagement = three(client)

    assert choose(client, engagement, "X999").json()["book_amount"] == "100.00"
    assert choose(client, engagement, "C002").json()["book_amount"] == "-50.00"


def test_only_a_current_year_customer_can_be_chosen_once(client: TestClient) -> None:  # noqa: F811
    engagement, _ = chosen(client)

    assert choose(client, engagement).status_code == 409
    assert choose(client, engagement, "C003").status_code == 404
    assert choose(client, engagement, "NOBODY").status_code == 404
    assert choose(client, str(uuid.uuid4())).status_code == 404


def test_a_request_a_different_reply_and_its_follow_through(client: TestClient) -> None:  # noqa: F811
    engagement, item = chosen(client)

    assert send(client, engagement, item).json()["status"] == "waiting"
    replied = record(client, engagement, item, action="reply", amount="350", direct=True).json()
    assert (replied["status"], replied["replied_amount"], replied["difference"]) == (
        "difference",
        "350.00",
        "-50.00",
    )
    assert page(client, engagement, "?show=needs_work")["total"] == 1
    done = record(
        client, engagement, item, action="investigated", outcome="not_misstatement"
    ).json()

    assert (done["status"], done["needs_work"]) == ("difference_explained", False)
    assert [e["action"] for e in done["history"]] == ["investigated", "reply", "sent"]
    assert done["history"][0]["recorded_at"]
    assert page(client, engagement, "?show=needs_work")["total"] == 0
    assert page(client, engagement)["customers"][0]["confirmation"] == done


def test_a_wrong_amount_is_corrected_by_a_new_entry(client: TestClient) -> None:  # noqa: F811
    engagement, item = chosen(client)
    send(client, engagement, item)
    record(client, engagement, item, action="reply", amount="4000.00", direct=True)

    fixed = record(client, engagement, item, action="reply", amount="400.00", direct=True).json()

    assert fixed["status"] == "agrees"
    assert [e["amount"] for e in fixed["history"]] == ["400.00", "4000.00", None]


def test_confirmations_change_no_figure_flag_or_check(client: TestClient) -> None:  # noqa: F811
    engagement = three(client)
    views = ("checks", "statutory-ageing", "operational-ageing", "party-summary", "exceptions")
    before = {v: get(client, engagement, v) for v in views}
    item = choose(client, engagement).json()["id"]
    send(client, engagement, item)
    record(client, engagement, item, action="reply", amount="1.00", direct=True)

    after = {v: get(client, engagement, v) for v in views}
    # The only change: the uninvestigated different reply is now listed as E10 (stage A2).
    flags = after["exceptions"]
    assert [o["code"] for o in flags.pop("other_exceptions")] == ["E10"]
    assert before["exceptions"].pop("other_exceptions") == []
    assert (flags["counts"].pop("E10"), before["exceptions"]["counts"].pop("E10")) == (1, 0)
    assert after == before


def test_a_step_that_does_not_fit_is_refused(client: TestClient) -> None:  # noqa: F811
    engagement, item = chosen(client)

    early = record(client, engagement, item, action="reply", amount="400.00", direct=True)
    send(client, engagement, item)
    twice = send(client, engagement, item)

    assert (early.status_code, twice.status_code) == (409, 409)
    history = page(client, engagement)["customers"][0]["confirmation"]["history"]
    assert [e["action"] for e in history] == ["sent"]


def test_dates_cannot_be_in_the_future_or_before_sending(client: TestClient) -> None:  # noqa: F811
    engagement, item = chosen(client)
    tomorrow = (date.today() + timedelta(days=1)).isoformat()
    yesterday = (date.today() - timedelta(days=1)).isoformat()

    assert send(client, engagement, item, happened_on=tomorrow).status_code == 409
    send(client, engagement, item)
    before = record(client, engagement, item, action="no_reply", happened_on=yesterday)

    assert before.status_code == 409
    assert "before the request was sent" in before.json()["detail"]


@pytest.mark.parametrize(
    "body",
    [
        {"action": "sent", "reply_necessary": False},
        {"action": "sent", "reply_necessary": False, "control_confirmed": False},
        {"action": "sent", "control_confirmed": True},
        {"action": "sent", "reply_necessary": "yes", "control_confirmed": True},
        {"action": "reply", "amount": "1.00"},
        {"action": "reply", "direct": True},
        {"action": "reply", "amount": 1, "direct": True},
        {"action": "reply", "amount": "1.005", "direct": True},
        {"action": "withdrawn", "amount": "1.00"},
        {"action": "withdrawn", "outcome": "reliable"},
        {"action": "alternative"},
        {"action": "alternative", "outcome": "misstatement"},
        {"action": "refused", "outcome": "reasonable"},
        {"action": "closed"},
        {"action": "withdrawn", "note": "  "},
        {"action": "withdrawn", "note": "x" * 2001},
        {"action": "withdrawn", "note": "a\x00b"},
        {"action": "withdrawn", "happened_on": "31/03/2026"},
        {"action": "withdrawn", "who": "me"},
    ],
)
def test_incomplete_or_mixed_entries_are_refused(
    client: TestClient,  # noqa: F811
    body: dict[str, Any],
) -> None:
    engagement, item = chosen(client)

    assert record(client, engagement, item, **body).status_code == 422
    assert page(client, engagement)["customers"][0]["confirmation"]["history"] == []


def test_one_engagement_cannot_reach_anothers_confirmation(client: TestClient) -> None:  # noqa: F811
    mine = three(client)
    _, theirs = chosen(client)

    assert send(client, mine, theirs).status_code == 404
    assert page(client, mine)["summary"]["chosen"] == 0


def test_a_withdrawn_customer_is_not_counted_as_chosen(client: TestClient) -> None:  # noqa: F811
    engagement, item = chosen(client)

    record(client, engagement, item, action="withdrawn", note="Chosen by mistake")

    result = page(client, engagement)
    assert (result["summary"]["chosen"], result["summary"]["by_status"]) == (
        0,
        {"withdrawn": 1},
    )
    assert page(client, engagement, "?show=selected")["total"] == 0


@pytest.mark.parametrize("table", ["confirmation", "confirmation_entry"])
@pytest.mark.parametrize("verb", ["UPDATE {} SET created_at = now()", "DELETE FROM {}"])
def test_the_app_role_cannot_rewrite_history(
    app_connection: Connection, table: str, verb: str
) -> None:
    with pytest.raises(ProgrammingError) as caught:
        app_connection.execute(text(verb.format(table)))

    assert getattr(caught.value.orig, "sqlstate", None) == "42501"


@pytest.mark.parametrize(
    ("columns", "rule"),
    [
        ({"action": "sent", "reply_necessary": True}, "control_when_sent"),
        ({"action": "sent", "control_confirmed": True}, "necessary_when_asked"),
        ({"action": "reply", "amount": 1}, "reply_complete"),
        ({"action": "withdrawn", "amount": 1}, "reply_complete"),
        ({"action": "alternative"}, "outcome_valid"),
        ({"action": "withdrawn", "outcome": "reliable"}, "outcome_valid"),
        ({"action": "reply", "amount": "1.005", "direct": True}, "amount_exact_money"),
        ({"action": "nothing"}, "action_valid"),
        ({"action": "withdrawn", "note": " "}, "note_valid"),
    ],
)
def test_the_database_itself_refuses_mixed_entries(
    owner_connection: Connection, columns: dict[str, Any], rule: str
) -> None:
    from tests.test_db_rules import make_engagement

    ids = make_engagement(owner_connection)
    confirmation = owner_connection.execute(
        text(
            "INSERT INTO confirmation (engagement_id, period_id, party_code, book_amount) "
            "VALUES (:engagement, :period, 'C001', 1) RETURNING id"
        ),
        {"engagement": ids["engagement"], "period": ids["period"]},
    ).scalar_one()
    values = {"confirmation_id": confirmation, "happened_on": TODAY, "note": "n", **columns}
    names = ", ".join(values)
    marks = ", ".join(f":{name}" for name in values)
    # The column names come from this file's own list above, never from outside.
    statement = f"INSERT INTO confirmation_entry ({names}) VALUES ({marks})"  # noqa: S608

    with pytest.raises(IntegrityError, match=f"ck_confirmation_entry_{rule}"):
        owner_connection.execute(text(statement), values)
