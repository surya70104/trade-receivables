"""Stage A3: the test date and evidence examined on cards, and why and how a customer was
chosen (DEC-31)."""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Connection, text
from sqlalchemy.exc import ProgrammingError

from tests.test_api_operational import get
from tests.test_api_paper import (
    CARD,
    CHOICE,
    add_card,
    engagement_with_bills,
    paper,
    pdf_text,
    url,
)
from tests.test_api_upload import client  # noqa: F401  (client is a fixture)


def printed(client: TestClient, engagement: str) -> str:  # noqa: F811
    return " ".join(pdf_text(client.get(url(engagement, "paper/pdf")).content).split())


def test_a_card_keeps_its_test_date_and_evidence(client: TestClient) -> None:  # noqa: F811
    engagement = engagement_with_bills(client)

    saved = add_card(client, engagement, evidence_examined="  Invoice copy  ").json()

    assert (saved["current"]["test_date"], saved["current"]["evidence_examined"]) == (
        "2026-04-05",
        "Invoice copy",
    )
    words = printed(client, engagement)
    assert "Test date: 05 Apr 2026" in words and "Evidence examined: Invoice copy" in words
    assert not any(
        "without a test date" in item for item in paper(client, engagement)["content"]["open_items"]
    )


@pytest.mark.parametrize(
    "changes",
    [
        {"test_date": None},
        {"test_date": "05/04/2026"},
        {"evidence_examined": " "},
        {"evidence_examined": "a\x00b"},
        {"evidence_examined": "x" * 5001},
        {"conclusion": "not a field of a card"},
    ],
)
def test_a_card_without_them_is_refused(client: TestClient, changes: dict[str, Any]) -> None:  # noqa: F811
    engagement = engagement_with_bills(client)

    assert add_card(client, engagement, **changes).status_code == 422
    body = {k: v for k, v in CARD.items() if k != "test_date"}
    assert client.post(url(engagement, "procedures"), json=body).status_code == 422


def test_a_test_cannot_be_dated_in_the_future(client: TestClient) -> None:  # noqa: F811
    engagement = engagement_with_bills(client)
    tomorrow = (date.today() + timedelta(days=1)).isoformat()

    response = add_card(client, engagement, test_date=tomorrow)

    assert response.status_code == 400
    assert get(client, engagement, "procedures")["procedures"] == []


def choose(client: TestClient, engagement: str, **body: Any) -> Any:  # noqa: F811
    return client.post(url(engagement, "confirmations"), json={"party_code": "C001", **body})


def test_choosing_records_why_and_how(client: TestClient) -> None:  # noqa: F811
    engagement = engagement_with_bills(client)

    response = choose(client, engagement, **CHOICE)

    assert response.status_code == 201, response.text
    selection = response.json()["selection"]
    assert (selection["reason"], selection["method"]) == ("Largest balance", "Picked by value")
    words = printed(client, engagement)
    assert "Why chosen: Largest balance Selection method: Picked by value" in words


@pytest.mark.parametrize(
    "body",
    [
        {"recorded_by": "Asha Made-up"},
        {"selection_reason": "why", "recorded_by": "Asha Made-up"},
        {"selection_method": "how", "recorded_by": "Asha Made-up"},
        {"selection_reason": " ", "selection_method": "how", "recorded_by": "Asha Made-up"},
        {"selection_reason": "why", "selection_method": "x" * 201, "recorded_by": "Asha Made-up"},
    ],
)
def test_choosing_without_both_is_refused(client: TestClient, body: dict[str, Any]) -> None:  # noqa: F811
    engagement = engagement_with_bills(client)

    assert choose(client, engagement, **body).status_code == 422
    assert get(client, engagement, "confirmations")["summary"]["chosen"] == 0


def test_a_reason_is_recorded_once(client: TestClient) -> None:  # noqa: F811
    engagement = engagement_with_bills(client)
    item = choose(client, engagement, **CHOICE).json()["id"]
    again = client.post(url(engagement, f"confirmations/{item}/selection"), json=CHOICE)

    assert again.status_code == 409
    other = engagement_with_bills(client)
    wrong = client.post(url(other, f"confirmations/{item}/selection"), json=CHOICE)
    assert wrong.status_code == 404


def test_an_earlier_choice_shows_not_recorded_until_it_is_added(
    client: TestClient,  # noqa: F811
    app_connection: Connection,
) -> None:
    engagement = engagement_with_bills(client)
    # A confirmation as saved before stage A3: no selection row.
    item = str(
        app_connection.execute(
            text(
                "INSERT INTO confirmation (engagement_id, period_id, party_code, book_amount) "
                "SELECT engagement_id, id, 'C001', 500 FROM period "
                "WHERE engagement_id = :e AND kind = 'current' RETURNING id"
            ),
            {"e": engagement},
        ).scalar_one()
    )

    content = paper(client, engagement)["content"]
    assert content["confirmations"]["customers"][0]["confirmation"]["selection"] is None
    assert "Chosen customers with no selection reason recorded: 1" in content["open_items"]
    assert "Why chosen: not recorded" in printed(client, engagement)

    added = client.post(url(engagement, f"confirmations/{item}/selection"), json=CHOICE)

    assert added.status_code == 201, added.text
    assert added.json()["selection"]["method"] == "Picked by value"


@pytest.mark.parametrize(
    "statement",
    ["UPDATE confirmation_selection SET reason = 'x'", "DELETE FROM confirmation_selection"],
)
def test_the_app_account_cannot_rewrite_selections(
    app_connection: Connection, statement: str
) -> None:
    with pytest.raises(ProgrammingError) as caught:
        app_connection.execute(text(statement))

    assert getattr(caught.value.orig, "sqlstate", None) == "42501"
