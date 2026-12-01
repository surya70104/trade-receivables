"""What lenses five (SA 230) and six (quality review) added to the paper (DEC-39)."""

from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient

from oak_receivables.services import ai_draft
from oak_receivables.services.review_attention import review_attention
from tests.test_api_paper import (
    do_review,
    engagement_with_bills,
    paper,
    pdf_text,
    sign,
    url,
    write,
)
from tests.test_api_upload import client  # noqa: F401  (client is a fixture)

KINDS = ("significant_matters", "discussions", "inconsistencies")
MISSING = (
    "No significant matters and judgments are recorded",
    "No discussions of significant matters are recorded",
    "Nothing is recorded about information that disagrees with the conclusion",
)


def pdf_words(client: TestClient, engagement: str, version: str = "current") -> str:  # noqa: F811
    data = client.get(url(engagement, f"paper/pdf?version={version}")).content
    return " ".join(pdf_text(data).split())


def test_the_three_records_are_pending_until_written(client: TestClient) -> None:  # noqa: F811
    engagement = engagement_with_bills(client)
    content = paper(client, engagement)["content"]

    assert set(MISSING) <= set(content["open_items"])
    assert all(content[kind] is None for kind in KINDS)
    assert "Significant matters and judgments Not recorded." in pdf_words(client, engagement)

    for kind in KINDS:
        assert write(client, engagement, f"None ({kind}, made-up)", kind=kind).status_code == 201

    content = paper(client, engagement)["content"]
    assert not set(MISSING) & set(content["open_items"])
    assert content["discussions"]["body"] == "None (discussions, made-up)"
    words = pdf_words(client, engagement)
    for kind in KINDS:
        assert f"None ({kind}, made-up)" in words
    assert "For the reviewer: matters the app found" in words


def test_what_the_auditor_wrote_there_is_never_given_to_an_ai(
    client: TestClient,  # noqa: F811
) -> None:
    engagement = engagement_with_bills(client)
    for kind in KINDS:
        write(client, engagement, f"SecretMatter {kind}", kind=kind)

    assert "SecretMatter" not in str(ai_draft.figures(paper(client, engagement)["content"]))


def test_approval_needs_what_was_reviewed_and_keeps_it(client: TestClient) -> None:  # noqa: F811
    engagement = engagement_with_bills(client)
    write(client, engagement)
    assert sign(client, engagement).status_code == 201

    refused = do_review(client, engagement, reviewed="  ")

    assert refused.status_code == 409 and "what you reviewed" in refused.json()["detail"]
    approved = do_review(client, engagement, reviewed="Cards 1 and 2 and the signed PDF")
    assert approved.status_code == 201, approved.text
    newest = approved.json()["signatures"][0]
    assert newest["reviewed"] == "Cards 1 and 2 and the signed PDF"
    assert "Reviewed: Cards 1 and 2 and the signed PDF." in pdf_words(client, engagement, "signed")


def test_a_return_does_not_need_it(client: TestClient) -> None:  # noqa: F811
    engagement = engagement_with_bills(client)
    write(client, engagement)
    sign(client, engagement)

    returned = do_review(client, engagement, decision="returned", reviewed="")

    assert returned.status_code == 201
    assert returned.json()["signatures"][0]["reviewed"] is None


def made(**changes: Any) -> dict[str, Any]:
    content: dict[str, Any] = {
        "tie_out": {"years": [{"kind": "current", "checks": []}]},
        "exceptions": {"items": [], "other": []},
        "confirmations": {"customers": []},
        "procedures": [],
    }
    return {**content, **changes}


def customer(status: str, **more: Any) -> dict[str, Any]:
    return {"party_code": "C001", "confirmation": {"status": status, **more}}


@pytest.mark.parametrize(
    ("content", "line"),
    [
        (
            made(
                tie_out={
                    "years": [{"kind": "prior", "checks": [{"code": "C3", "result": "failed"}]}]
                }
            ),
            "Previous year: total check C3 failed.",
        ),
        (
            made(confirmations={"customers": [customer("misstatement")]}),
            "Confirmation C001: a misstatement is recorded.",
        ),
        (
            made(confirmations={"customers": [customer("alternative_done")]}),
            "Confirmation C001: other procedures were judged enough instead of a reply.",
        ),
        (
            made(confirmations={"customers": [customer("agrees", necessary_reply_missing=True)]}),
            "Confirmation C001: a reply marked necessary is missing.",
        ),
        (
            made(
                exceptions={
                    "items": [],
                    "other": [{"code": "E09", "explained": True, "period": "current"}],
                }
            ),
            "Current year: the book difference rests on the reason recorded.",
        ),
        (
            made(
                procedures=[{"number": 3, "current": {"withdrawn": False, "outcome": "exception"}}]
            ),
            "Procedure card 3 records an exception.",
        ),
        (
            made(exceptions={"items": [{"response": {"status": "follow_up"}}], "other": []}),
            "Warnings about bills marked follow-up needed: 1.",
        ),
    ],
)
def test_each_matter_a_reviewer_should_see_is_listed(content: dict[str, Any], line: str) -> None:
    assert review_attention(content) == [line]


def test_settled_work_and_withdrawn_cards_are_not_listed() -> None:
    content = made(
        confirmations={"customers": [customer("agrees"), customer("no_disagreement")]},
        procedures=[{"number": 1, "current": {"withdrawn": True, "outcome": "exception"}}],
        exceptions={"items": [{"response": None}], "other": []},
    )

    assert review_attention(content) == []
