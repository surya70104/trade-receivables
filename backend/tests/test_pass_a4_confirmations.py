"""Stage A4: negative confirmation requests (SA 505 paragraph 15) and undelivered requests
(DEC-31)."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Connection, text
from sqlalchemy.exc import IntegrityError

from oak_receivables.services import confirmation_rules as rules
from oak_receivables.services.confirmation_rules import Step, evaluate
from tests.test_api_confirmations import chosen, page, record
from tests.test_api_paper import paper, pdf_text, url
from tests.test_api_upload import client  # noqa: F401  (client is a fixture)

BOOK = Decimal("400.00")
CONDITIONS = dict.fromkeys(rules.NEGATIVE_CONDITIONS, True)
NEGATIVE = Step("sent", reply_necessary=False, request_type="negative")
POSITIVE = Step("sent", reply_necessary=True, request_type="positive")


# ---- the rules ----------------------------------------------------------------


def test_silence_after_a_negative_request_is_not_agreement() -> None:
    state = evaluate(BOOK, [NEGATIVE, Step("no_reply")])

    assert (state.status, state.request_type) == ("no_disagreement", "negative")
    assert (state.replied_amount, state.difference, state.alerts) == (None, None, ())
    assert state.status != "agrees"


def test_silence_after_a_positive_request_is_still_a_non_response() -> None:
    state = evaluate(BOOK, [POSITIVE, Step("no_reply")])

    assert state.status == "no_response"
    assert state.alerts == (rules.NON_RESPONSE, rules.NECESSARY_NOT_OBTAINED)


def test_an_old_request_without_a_type_reads_as_positive() -> None:
    old = Step("sent", reply_necessary=False)

    assert evaluate(BOOK, [old, Step("no_reply")]).status == "no_response"


@pytest.mark.parametrize("sent", [POSITIVE, NEGATIVE])
def test_undelivered_needs_other_procedures(sent: Step) -> None:
    state = evaluate(BOOK, [sent, Step("undelivered")])

    assert state.status == "undelivered" and rules.UNDELIVERED in state.alerts
    assert state.needs_work and "alternative" in state.allowed
    done = evaluate(BOOK, [sent, Step("undelivered"), Step("alternative", outcome="sufficient")])
    assert done.status == "alternative_done"


def test_an_undelivered_request_can_be_sent_again() -> None:
    state = evaluate(BOOK, [POSITIVE, Step("undelivered"), POSITIVE])

    assert state.status == "waiting"


def test_a_disagreement_to_a_negative_request_is_investigated_like_any_other() -> None:
    state = evaluate(BOOK, [NEGATIVE, Step("reply", amount=Decimal("1.00"), direct=True)])

    assert (state.status, state.alerts) == ("difference", (rules.DIFFERENCE,))


# ---- through the API and database -----------------------------------------------


def send(client: TestClient, engagement: str, item: str, **changes: Any) -> Any:  # noqa: F811
    body = {
        "action": "sent",
        "control_confirmed": True,
        "request_type": "negative",
        "only_substantive": True,
        **CONDITIONS,
        **changes,
    }
    return record(client, engagement, item, **{k: v for k, v in body.items() if v is not None})


def history(client: TestClient, engagement: str) -> Any:  # noqa: F811
    return page(client, engagement)["customers"][0]["confirmation"]["history"]


def test_a_negative_request_with_all_conditions_is_recorded(client: TestClient) -> None:  # noqa: F811
    engagement, item = chosen(client)

    response = send(client, engagement, item)

    assert response.status_code == 201, response.text
    result = response.json()
    assert (result["status"], result["request_type"], result["reply_necessary"]) == (
        "waiting",
        "negative",
        False,
    )
    assert result["history"][0]["only_substantive"] is True
    final = record(client, engagement, item, action="no_reply").json()
    assert final["status"] == "no_disagreement" and final["replied_amount"] is None


@pytest.mark.parametrize("condition", rules.NEGATIVE_CONDITIONS)
@pytest.mark.parametrize("value", [False, None])
def test_the_only_procedure_needs_every_condition(
    client: TestClient,  # noqa: F811
    condition: str,
    value: bool | None,
) -> None:
    engagement, item = chosen(client)

    response = send(client, engagement, item, **{condition: value})

    assert response.status_code == 422
    assert "paragraph 15" in response.text
    assert history(client, engagement) == []


def test_a_negative_request_beside_other_procedures_needs_no_conditions(
    client: TestClient,  # noqa: F811
) -> None:
    engagement, item = chosen(client)
    none = dict.fromkeys(rules.NEGATIVE_CONDITIONS)

    response = send(client, engagement, item, only_substantive=False, **none)

    assert response.status_code == 201, response.text


@pytest.mark.parametrize(
    "changes",
    [
        {"request_type": None},
        {"request_type": "either"},
        {"only_substantive": None},
        {"reply_necessary": True},
        {"reply_necessary": False},
        {"only_substantive": False},
        {"request_type": "positive", "reply_necessary": False},
    ],
)
def test_mixed_answers_are_refused(client: TestClient, changes: dict[str, Any]) -> None:  # noqa: F811
    engagement, item = chosen(client)

    assert send(client, engagement, item, **changes).status_code == 422
    assert history(client, engagement) == []


def test_undelivered_is_recorded_separately_and_printed(client: TestClient) -> None:  # noqa: F811
    engagement, item = chosen(client)
    send(client, engagement, item)

    result = record(client, engagement, item, action="undelivered").json()

    assert result["status"] == "undelivered" and result["needs_work"] is True
    assert page(client, engagement)["summary"]["by_status"] == {"undelivered": 1}
    words = " ".join(pdf_text(client.get(url(engagement, "paper/pdf")).content).split())
    assert "Returned undelivered" in words and "negative request" in words
    assert paper(client, engagement)["content"]["confirmations"]["summary"]["needs_work"] == 1


def test_undelivered_cannot_come_before_sending_or_be_dated_earlier(
    client: TestClient,  # noqa: F811
) -> None:
    engagement, item = chosen(client)
    assert record(client, engagement, item, action="undelivered").status_code == 409
    send(client, engagement, item, happened_on=date.today().isoformat())

    early = record(client, engagement, item, action="undelivered", happened_on="2020-01-01")

    assert early.status_code == 409


@pytest.mark.parametrize(
    ("columns", "rule"),
    [
        ({"request_type": "negative"}, "negative_conditions"),
        ({"request_type": "negative", "only_substantive": True}, "negative_conditions"),
        ({"request_type": "positive", "only_substantive": False}, "negative_conditions"),
        ({"only_substantive": True}, "negative_conditions"),
        ({"request_type": "other"}, "request_type_valid"),
        (
            {"request_type": "negative", "only_substantive": False, "reply_necessary": True},
            "negative_needs_no_reply",
        ),
    ],
)
def test_the_database_enforces_paragraph_15(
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
    values = {
        "confirmation_id": confirmation,
        "action": "sent",
        "happened_on": "2026-04-01",
        "note": "n",
        "reply_necessary": False,
        "control_confirmed": True,
        **columns,
    }
    names = ", ".join(values)
    marks = ", ".join(f":{name}" for name in values)
    # The column names come from this file's own list above, never from outside.
    statement = f"INSERT INTO confirmation_entry ({names}) VALUES ({marks})"  # noqa: S608

    with pytest.raises(IntegrityError, match=f"ck_confirmation_entry_{rule}"):
        owner_connection.execute(text(statement), values)
