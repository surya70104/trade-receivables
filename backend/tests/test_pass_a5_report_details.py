"""Stage A5: the details in section 1 of the paper (DEC-31)."""

from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient

from oak_receivables.services import ai_draft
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

MISSING = ("No accounting framework is recorded", "No report date is recorded")


def section_one(client: TestClient, engagement: str, version: str = "current") -> str:  # noqa: F811
    words = pdf_text(client.get(url(engagement, f"paper/pdf?version={version}")).content)
    part = words[words.index("1. Header and scope") : words.index("2. Objective")]
    return " ".join(part.split())


def test_section_one_says_what_is_not_recorded(client: TestClient) -> None:  # noqa: F811
    engagement = engagement_with_bills(client)

    content = paper(client, engagement)["content"]

    assert content["accounting_framework"] is None and content["report_date"] is None
    assert set(MISSING) <= set(content["open_items"])
    words = section_one(client, engagement)
    for line in (
        "Accounting framework: not recorded",
        "Report date: not recorded",
        "Preparer: Not signed",
        "Reviewer: Not reviewed",
        "Pending matters",
        "No report date is recorded",
    ):
        assert line in words


def test_section_one_states_how_ages_are_counted(client: TestClient) -> None:  # noqa: F811
    engagement = engagement_with_bills(client)

    rules = " ".join(paper(client, engagement)["content"]["ageing_method"])

    for words in (
        "transaction date",
        "The bill date is not used",
        "exactly 1 year is 1-2 years",
        "exactly 2 years is 2-3 years",
        "More than 3 years means over 3 years",
        "28 February 2025",
    ):
        assert words in rules
    printed = section_one(client, engagement)
    assert "How Schedule III ages are counted" in printed
    assert "exactly 2 years is 2-3 years" in printed
    assert "calendar anniversaries" in printed


def test_the_typed_details_are_printed(client: TestClient) -> None:  # noqa: F811
    engagement = engagement_with_bills(client)

    assert write(client, engagement, "Ind AS", "accounting_framework").status_code == 201
    assert write(client, engagement, "2026-06-30", "report_date").status_code == 201

    content = paper(client, engagement)["content"]
    assert content["accounting_framework"]["body"] == "Ind AS"
    assert not set(MISSING) & set(content["open_items"])
    words = section_one(client, engagement)
    assert "Accounting framework: Ind AS" in words and "Report date: 30 Jun 2026" in words


@pytest.mark.parametrize(
    ("kind", "body"),
    [
        ("accounting_framework", "x" * 201),
        ("accounting_framework", " "),
        ("report_date", "30-06-2026"),
        ("report_date", "20260630"),
        ("report_date", "2026-02-30"),
        ("report_date", "9999-12-31"),
        ("report_date", "soon"),
        ("preparer", "someone"),
    ],
)
def test_wrong_details_are_refused(client: TestClient, kind: str, body: str) -> None:  # noqa: F811
    engagement = engagement_with_bills(client)

    assert write(client, engagement, body, kind).status_code == 422
    assert paper(client, engagement)["content"]["report_date"] is None


def test_the_signed_copy_names_preparer_then_reviewer(client: TestClient) -> None:  # noqa: F811
    engagement = engagement_with_bills(client)
    write(client, engagement)
    response = sign(client, engagement)
    assert response.status_code == 201, response.text

    signed_words = section_one(client, engagement, "signed")
    assert "Preparer: Asha Made-up (Name typed, identity not checked)" in signed_words
    assert "Reviewer: Not reviewed" in signed_words

    response = do_review(client, engagement, note="Seen the pending matters")
    assert response.status_code == 201, response.text

    approved = section_one(client, engagement, "signed")
    assert "Reviewer: Ravi Made-up (Name typed, identity not checked): approved" in approved


def test_the_details_are_not_sent_to_the_ai(client: TestClient) -> None:  # noqa: F811
    engagement = engagement_with_bills(client)
    write(client, engagement, "SecretFramework", "accounting_framework")
    write(client, engagement, "2026-06-30", "report_date")
    content: dict[str, Any] = paper(client, engagement)["content"]

    sent = str(ai_draft.figures(content))

    assert "SecretFramework" not in sent and "2026-06-30" not in sent
