"""Stage A2: a missing due date is information, and two exceptions that are not about one bill
(DEC-31)."""

from __future__ import annotations

from datetime import date
from typing import Any

from fastapi.testclient import TestClient

from tests.test_api_operational import get
from tests.test_api_paper import CHOICE, paper, pdf_text, url
from tests.test_api_statutory import customer, full, loaded
from tests.test_api_upload import client  # noqa: F401  (client is a fixture)
from tests.test_pass_a1_reconciliation import balance, engagement_with, explain

TODAY = date.today().isoformat()


def codes(items: list[dict[str, Any]]) -> list[str]:
    return [item["code"] for item in items]


def test_only_a_missing_due_date_is_information(client: TestClient) -> None:  # noqa: F811
    engagement = loaded(client, [full(**{"Due date": None, "Amount": -5})], [customer("C001")])

    items = get(client, engagement, "exceptions")["exceptions"]

    severity = {i["code"]: i["severity"] for i in items}
    assert severity == {"E03": "attention", "E08": "information"}
    open_items = paper(client, engagement)["content"]["open_items"]
    # Only the credit flag counts as unanswered work.
    assert "Exception flags with no response: 1" in open_items


def test_an_information_flag_can_still_be_answered(client: TestClient) -> None:  # noqa: F811
    engagement = loaded(client, [full(**{"Due date": None})], [customer("C001")])
    [flag] = get(client, engagement, "exceptions")["exceptions"]

    response = client.post(
        url(engagement, "exception-responses"),
        json={
            "bill_id": flag["bill_id"],
            "code": "E08",
            "status": "reviewed",
            "note": "n",
            "recorded_by": "Asha Made-up",
        },
    )

    assert response.status_code == 201


def test_a_mismatch_is_listed_until_the_amounts_agree(client: TestClient) -> None:  # noqa: F811
    engagement = engagement_with(client)

    result = get(client, engagement, "exceptions")

    [item] = result["other_exceptions"]
    assert (item["code"], item["period"], item["difference"], item["explained"]) == (
        "E09",
        "current",
        "-0.01",
        False,
    )
    assert result["counts"]["E09"] == 1
    # Bill flags and their total are counted as before.
    assert result["total"] == len(result["exceptions"])
    open_items = paper(client, engagement)["content"]["open_items"]
    assert "Book-to-bill mismatches with no reason: 1" in open_items

    explain(client, engagement)
    [explained] = get(client, engagement, "exceptions")["other_exceptions"]
    assert explained["explained"] is True
    open_items = paper(client, engagement)["content"]["open_items"]
    assert not any("mismatches" in item for item in open_items)

    balance(client, engagement, "99.99")
    assert get(client, engagement, "exceptions")["other_exceptions"] == []


def test_no_mismatch_within_the_allowed_difference_or_without_a_balance(
    client: TestClient,  # noqa: F811
) -> None:
    within = engagement_with(client)
    client.put(
        url(within, "settings"), json={"book_tolerance": "1.00", "recorded_by": "Asha Made-up"}
    )
    without = engagement_with(client, None)

    for engagement in (within, without):
        assert get(client, engagement, "exceptions")["other_exceptions"] == []


def test_an_uninvestigated_confirmation_difference_is_listed_then_cleared(
    client: TestClient,  # noqa: F811
) -> None:
    engagement = engagement_with(client, None)
    item = client.post(
        url(engagement, "confirmations"), json={"party_code": "C001", **CHOICE}
    ).json()["id"]

    def record(**body: Any) -> None:
        response = client.post(
            url(engagement, f"confirmations/{item}/entries"),
            json={"happened_on": TODAY, "note": "n", "recorded_by": "Asha Made-up", **body},
        )
        assert response.status_code == 201, response.text

    record(
        action="sent",
        reply_necessary=False,
        control_confirmed=True,
        request_type="positive",
    )
    assert get(client, engagement, "exceptions")["other_exceptions"] == []
    record(action="reply", amount="90.00", direct=True)

    [found] = get(client, engagement, "exceptions?code=E10")["other_exceptions"]
    assert (found["party_code"], found["party_name"], found["difference"]) == (
        "C001",
        "Name C001",
        "-9.99",
    )
    assert get(client, engagement, "exceptions?code=E10")["exceptions"] == []
    assert get(client, engagement, "exceptions?period=prior")["other_exceptions"] == []

    record(action="investigated", outcome="not_misstatement")
    assert get(client, engagement, "exceptions")["other_exceptions"] == []


def test_the_paper_and_pdf_carry_the_other_exceptions(client: TestClient) -> None:  # noqa: F811
    engagement = engagement_with(client)

    content = paper(client, engagement)["content"]

    assert codes(content["exceptions"]["other"]) == ["E09"]
    printed = " ".join(pdf_text(client.get(url(engagement, "paper/pdf")).content).split())
    assert "Other exceptions (not about one bill)" in printed
    assert "E09 Book-to-bill" in printed
