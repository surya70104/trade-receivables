"""DEC-44: loss allowance, related-party category and director interest. Recorded and shown only."""

from __future__ import annotations

from decimal import Decimal
from typing import Any

import pytest
from fastapi.testclient import TestClient

from tests.test_api_paper import engagement_with_bills, paper, pdf_text, url
from tests.test_api_upload import client  # noqa: F401  (client is a fixture)

WHO = {"recorded_by": "Asha Made-up"}


def allowance(client: TestClient, engagement: str, **changes: Any) -> Any:  # noqa: F811
    body = {"year": "current", "amount": "1000.00", "basis": "Management working, sheet 3", **WHO}
    return client.post(url(engagement, "loss-allowance"), json={**body, **changes})


def party(client: TestClient, engagement: str, **changes: Any) -> Any:  # noqa: F811
    body = {
        "party_code": "C001",
        "related_party": False,
        "director_interest": False,
        "note": "",
        **WHO,
    }
    return client.post(url(engagement, "party-disclosures"), json={**body, **changes})


def read(client: TestClient, engagement: str) -> dict[str, Any]:  # noqa: F811
    result: dict[str, Any] = client.get(url(engagement, "disclosures")).json()
    return result


def words(client: TestClient, engagement: str) -> str:  # noqa: F811
    return " ".join(pdf_text(client.get(url(engagement, "paper/pdf")).content).split())


def test_nothing_is_recorded_at_first_and_the_paper_says_so(client: TestClient) -> None:  # noqa: F811
    engagement = engagement_with_bills(client)

    data = read(client, engagement)

    assert all(y["allowance"] is None and y["after_allowance"] is None for y in data["years"])
    assert data["totals"]["customers_without_record"] == len(data["customers"]) > 0
    pending = paper(client, engagement)["content"]["open_items"]
    assert "No loss allowance is recorded for the current year" in pending
    assert any("not recorded for" in item and "customer" in item for item in pending)


def test_a_loss_allowance_is_shown_against_the_gross_and_never_calculated(
    client: TestClient,  # noqa: F811
) -> None:
    engagement = engagement_with_bills(client)
    gross = Decimal(read(client, engagement)["years"][0]["gross_receivables"])

    saved = allowance(client, engagement, amount="1234.50")

    assert saved.status_code == 201, saved.text
    year = saved.json()["years"][0]
    assert Decimal(year["allowance"]["amount"]) == Decimal("1234.50")
    assert Decimal(year["after_allowance"]) == gross - Decimal("1234.50")
    assert year["allowance"]["recorded_by"] == "Asha Made-up"
    pending = paper(client, engagement)["content"]["open_items"]
    assert "No loss allowance is recorded for the current year" not in pending
    printed = words(client, engagement)
    assert "loss allowance entered Rs 1,234.50" in printed
    assert "Source given: Management working, sheet 3" in printed


def test_an_earlier_allowance_stays_in_the_history(client: TestClient) -> None:  # noqa: F811
    engagement = engagement_with_bills(client)
    allowance(client, engagement, amount="100.00")

    newest = allowance(client, engagement, amount="250.00").json()["years"][0]

    assert newest["allowance"]["amount"] == "250.00"
    assert [h["amount"] for h in newest["history"]] == ["250.00", "100.00"]


@pytest.mark.parametrize(
    "changes",
    [
        {"amount": "-1.00"},
        {"amount": "1.005"},
        {"amount": "abc"},
        {"amount": 100},
        {"basis": "  "},
        {"year": "next"},
        {"recorded_by": " "},
        {"extra": "x"},
    ],
)
def test_an_odd_allowance_is_refused(client: TestClient, changes: dict[str, Any]) -> None:  # noqa: F811
    engagement = engagement_with_bills(client)

    assert allowance(client, engagement, **changes).status_code == 422
    assert read(client, engagement)["years"][0]["allowance"] is None


def test_a_zero_allowance_is_a_real_answer(client: TestClient) -> None:  # noqa: F811
    engagement = engagement_with_bills(client)

    assert allowance(client, engagement, amount="0.00").status_code == 201
    assert (
        "No loss allowance is recorded for the current year"
        not in (paper(client, engagement)["content"]["open_items"])
    )


def test_a_customer_can_be_recorded_as_a_related_party_with_a_director_interest(
    client: TestClient,  # noqa: F811
) -> None:
    engagement = engagement_with_bills(client)
    before = read(client, engagement)["totals"]["customers_without_record"]

    saved = party(
        client,
        engagement,
        related_party=True,
        related_category="subsidiary",
        director_interest=True,
        note="Section 188 approval ref 4 (made-up)",
    )

    assert saved.status_code == 201, saved.text
    data = saved.json()
    mine = next(c for c in data["customers"] if c["party_code"] == "C001")
    assert mine["record"]["related_category"] == "subsidiary"
    assert data["totals"]["customers_without_record"] == before - 1
    assert Decimal(data["totals"]["related_party_net"]) == Decimal(mine["net"])
    assert Decimal(data["totals"]["director_interest_net"]) == Decimal(mine["net"])
    assert Decimal(data["totals"]["by_category"]["subsidiary"]) == Decimal(mine["net"])
    printed = words(client, engagement)
    assert "C001" in printed and "Subsidiary" in printed


def test_the_newest_record_for_a_customer_is_the_current_one(client: TestClient) -> None:  # noqa: F811
    engagement = engagement_with_bills(client)
    party(client, engagement, related_party=True, related_category="associate")

    data = party(client, engagement, related_party=False).json()

    mine = next(c for c in data["customers"] if c["party_code"] == "C001")
    assert mine["record"]["related_party"] is False
    assert Decimal(data["totals"]["related_party_net"]) == 0


@pytest.mark.parametrize(
    "changes",
    [
        {"related_party": True},
        {"related_party": False, "related_category": "holding"},
        {"related_party": True, "related_category": "friend"},
        {"party_code": "NOPE"},
        {"recorded_by": ""},
        {"related_party": "yes"},
    ],
)
def test_an_odd_party_record_is_refused(client: TestClient, changes: dict[str, Any]) -> None:  # noqa: F811
    engagement = engagement_with_bills(client)

    assert party(client, engagement, **changes).status_code in (404, 422)
    assert all(c["record"] is None for c in read(client, engagement)["customers"])


def test_the_records_are_never_given_to_an_ai(client: TestClient) -> None:  # noqa: F811
    from oak_receivables.services import ai_draft

    engagement = engagement_with_bills(client)
    allowance(client, engagement, amount="987654.32", basis="SecretBasis")
    party(client, engagement, related_party=True, related_category="holding", note="SecretNote")

    sent = str(ai_draft.figures(paper(client, engagement)["content"]))

    assert "SecretBasis" not in sent and "SecretNote" not in sent and "987654.32" not in sent


def test_an_unknown_engagement_has_no_disclosures(client: TestClient) -> None:  # noqa: F811
    import uuid

    assert client.get(url(str(uuid.uuid4()), "disclosures")).status_code == 404
