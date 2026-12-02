"""DEC-42 and DEC-43: materiality and risk in the header, the quality reviewer's step, and the
read-only lock after approval."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import pytest
from fastapi.testclient import TestClient

from tests.test_api_paper import (
    CHOICE,
    add_card,
    do_review,
    engagement_with_bills,
    paper,
    pdf_text,
    sign,
    signed,
    url,
    write,
)
from tests.test_api_upload import client  # noqa: F401  (client is a fixture)

WHO = {"recorded_by": "Asha Made-up"}


def words(client: TestClient, engagement: str, version: str = "current") -> str:  # noqa: F811
    data = client.get(url(engagement, f"paper/pdf?version={version}")).content
    return " ".join(pdf_text(data).split())


def quality(client: TestClient, engagement: str, **changes: Any) -> Any:  # noqa: F811
    body = {
        "approved_id": paper(client, engagement)["signatures"][0]["id"],
        "name": "Meera Made-up",
        "decision": "approved",
        "confirm": True,
        "note": "",
        "reviewed": "Cards and the signed PDF (made-up)",
    }
    return client.post(url(engagement, "paper/quality-review"), json={**body, **changes})


def unlock(client: TestClient, engagement: str, **changes: Any) -> Any:  # noqa: F811
    body = {"name": "Ravi Made-up", "reason": "A figure was wrong (made-up)", "confirm": True}
    return client.post(url(engagement, "paper/unlock"), json={**body, **changes})


def approved(client: TestClient) -> str:  # noqa: F811
    engagement = signed(client)
    assert do_review(client, engagement).status_code == 201
    return engagement


# ---- materiality, performance materiality and risk assessment ---------------------------------


def test_materiality_and_risk_are_pending_until_typed_and_printed(
    client: TestClient,  # noqa: F811
) -> None:
    engagement = engagement_with_bills(client)
    pending = paper(client, engagement)["content"]["open_items"]
    for item in (
        "No materiality is recorded",
        "No performance materiality is recorded",
        "No risk assessment is recorded",
    ):
        assert item in pending

    write(client, engagement, "150000.00", kind="materiality")
    write(client, engagement, "112500", kind="performance_materiality")
    write(client, engagement, "Significant risk of cut-off error (made-up)", kind="risk_assessment")

    content = paper(client, engagement)["content"]
    assert not [i for i in content["open_items"] if "materiality" in i or "risk assessment" in i]
    printed = words(client, engagement)
    assert "Materiality: Rs 1,50,000.00" in printed
    assert "Performance materiality: Rs 1,12,500.00" in printed
    assert "Risk assessment: Significant risk of cut-off error (made-up)" in printed


@pytest.mark.parametrize("body", ["", "abc", "-5", "0", "1.005", "1,000", "NaN"])
@pytest.mark.parametrize("kind", ["materiality", "performance_materiality"])
def test_an_odd_materiality_is_refused(client: TestClient, kind: str, body: str) -> None:  # noqa: F811
    engagement = engagement_with_bills(client)

    assert write(client, engagement, body, kind=kind).status_code == 422
    assert paper(client, engagement)["content"][kind] is None


# ---- the quality reviewer -----------------------------------------


def test_the_quality_reviewer_signs_after_the_reviewer(client: TestClient) -> None:  # noqa: F811
    engagement = approved(client)

    result = quality(client, engagement)

    assert result.status_code == 201, result.text
    newest = result.json()["signatures"][0]
    assert (newest["action"], newest["name"]) == ("quality_approved", "Meera Made-up")
    assert newest["reviewed"] == "Cards and the signed PDF (made-up)"
    assert result.json()["state"] == "quality_approved"
    printed = words(client, engagement, "signed")
    assert "Quality reviewer: Meera Made-up" in printed and "quality reviewed" in printed


def test_the_quality_reviewer_must_be_a_third_name(client: TestClient) -> None:  # noqa: F811
    engagement = approved(client)

    for name in ("Asha Made-up", "Ravi Made-up", "  ravi   MADE-UP "):
        refused = quality(client, engagement, name=name)
        assert refused.status_code == 409 and "must differ" in refused.json()["detail"]
    assert paper(client, engagement)["state"] == "approved"


def test_the_quality_reviewer_cannot_go_before_the_reviewer(client: TestClient) -> None:  # noqa: F811
    engagement = signed(client)
    waiting = paper(client, engagement)["signatures"][0]["id"]

    refused = quality(client, engagement, approved_id=waiting)

    assert refused.status_code == 409 and "no approval waiting" in refused.json()["detail"]


def test_a_quality_approval_says_what_was_reviewed_and_a_return_says_why(
    client: TestClient,  # noqa: F811
) -> None:
    engagement = approved(client)

    assert "what you reviewed" in quality(client, engagement, reviewed="").json()["detail"]
    assert quality(client, engagement, decision="returned", note="").status_code == 422
    returned = quality(
        client, engagement, decision="returned", note="Recheck (made-up)", reviewed=""
    )

    assert returned.status_code == 201, returned.text
    assert returned.json()["state"] == "quality_returned"
    # A return opens the paper again: it is no longer locked.
    assert add_card(client, engagement).status_code == 201
    assert sign(client, engagement).status_code == 201


def test_one_quality_review_for_each_approval(client: TestClient) -> None:  # noqa: F811
    engagement = approved(client)
    first = paper(client, engagement)["signatures"][0]["id"]
    assert quality(client, engagement).status_code == 201

    again = quality(client, engagement, approved_id=first, name="Someone Else")

    assert again.status_code == 409


# ---- the lock -----------------------------------------

CHANGES: dict[str, Callable[[TestClient, str], Any]] = {
    "balance": lambda c, e: c.put(
        url(e, "periods/current/book-balance"), json={"amount": "5.00", **WHO}
    ),
    "settings": lambda c, e: c.put(url(e, "settings"), json={"book_tolerance": "9", **WHO}),
    "confirmation": lambda c, e: c.post(
        url(e, "confirmations"), json={"party_code": "C001", **CHOICE}
    ),
    "procedure card": lambda c, e: add_card(c, e),
    "scope": lambda c, e: write(c, e, "New scope", kind="scope"),
    "conclusion": lambda c, e: write(c, e, "New conclusion"),
    "materiality": lambda c, e: write(c, e, "10", kind="materiality"),
}


@pytest.mark.parametrize("change", list(CHANGES))
def test_nothing_can_be_changed_while_the_paper_is_approved(
    client: TestClient,  # noqa: F811
    change: str,
) -> None:
    engagement = approved(client)

    refused = CHANGES[change](client, engagement)

    assert refused.status_code == 409 and "approved and locked" in refused.json()["detail"]
    assert paper(client, engagement)["state"] == "approved"


def test_the_lock_shows_on_the_engagement_and_survives_the_quality_review(
    client: TestClient,  # noqa: F811
) -> None:
    engagement = approved(client)
    assert client.get(f"/api/engagements/{engagement}").json()["locked"] is True

    quality(client, engagement)

    assert client.get(f"/api/engagements/{engagement}").json()["locked"] is True
    assert CHANGES["balance"](client, engagement).status_code == 409


def test_a_draft_or_signed_paper_is_not_locked(client: TestClient) -> None:  # noqa: F811
    engagement = signed(client)

    assert client.get(f"/api/engagements/{engagement}").json()["locked"] is False
    assert CHANGES["scope"](client, engagement).status_code == 201


def test_unlocking_needs_a_name_a_reason_and_a_locked_paper(client: TestClient) -> None:  # noqa: F811
    engagement = approved(client)

    assert unlock(client, engagement, reason="  ").status_code == 422
    assert unlock(client, engagement, confirm=False).status_code == 409
    assert unlock(client, signed(client)).status_code == 409  # a paper that is not locked


def test_unlocking_keeps_every_signature_and_the_signed_copy(client: TestClient) -> None:  # noqa: F811
    engagement = approved(client)
    quality(client, engagement)

    opened = unlock(client, engagement)

    assert opened.status_code == 201, opened.text
    body = opened.json()
    assert body["state"] == "unlocked"
    assert [s["action"] for s in body["signatures"]] == [
        "unlocked",
        "quality_approved",
        "approved",
        "prepared",
    ]
    assert body["signatures"][0]["note"] == "A figure was wrong (made-up)"
    assert client.get(f"/api/engagements/{engagement}").json()["locked"] is False
    # The signed copy is as it was, and says it was unlocked.
    printed = words(client, engagement, "signed")
    assert "UNLOCKED AFTER APPROVAL" in printed and "Made-up conclusion" in printed
    # Changes are possible again, the preparer must sign again, and it locks again on approval.
    assert CHANGES["scope"](client, engagement).status_code == 201
    assert sign(client, engagement).status_code == 201
    assert do_review(client, engagement, name="Someone Else").status_code == 201
    assert CHANGES["scope"](client, engagement).status_code == 409


def test_an_unlocked_paper_cannot_be_approved_unchanged_as_if_still_signed(
    client: TestClient,  # noqa: F811
) -> None:
    engagement = approved(client)
    unlock(client, engagement)

    refused = do_review(client, engagement)

    assert refused.status_code == 409
