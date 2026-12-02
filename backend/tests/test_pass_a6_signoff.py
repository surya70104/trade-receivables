"""Stage A6: the sign-off blocks with a clear basis, and the evaluation of everything else
that is pending (DEC-31)."""

from __future__ import annotations

from datetime import date
from typing import Any

import pytest
from fastapi.testclient import TestClient

from tests.test_api_paper import (
    CHOICE,
    do_review,
    engagement_with_bills,
    paper,
    pdf_text,
    sign,
    url,
    write,
)
from tests.test_api_upload import client  # noqa: F401  (client is a fixture)
from tests.test_pass_a1_reconciliation import balance, engagement_with, explain

TODAY = date.today().isoformat()
SENT = {
    "action": "sent",
    "reply_necessary": False,
    "control_confirmed": True,
    "request_type": "positive",
}


def confirmation(client: TestClient, engagement: str) -> str:  # noqa: F811
    response = client.post(url(engagement, "confirmations"), json={"party_code": "C001", **CHOICE})
    assert response.status_code == 201, response.text
    item: str = response.json()["id"]
    return item


def steps(client: TestClient, engagement: str, item: str, *entries: dict[str, Any]) -> None:  # noqa: F811
    for entry in entries:
        response = client.post(
            url(engagement, f"confirmations/{item}/entries"),
            json={"happened_on": TODAY, "note": "n", "recorded_by": "Asha Made-up", **entry},
        )
        assert response.status_code == 201, response.text


def ready(client: TestClient) -> tuple[str, str]:  # noqa: F811
    """An engagement with a conclusion and one chosen customer."""
    engagement = engagement_with_bills(client)
    write(client, engagement)
    return engagement, confirmation(client, engagement)


def pdf_words(client: TestClient, engagement: str, version: str = "current") -> str:  # noqa: F811
    data = client.get(url(engagement, f"paper/pdf?version={version}")).content
    return " ".join(pdf_text(data).split())


def blocking(client: TestClient, engagement: str) -> list[str]:  # noqa: F811
    result: list[str] = paper(client, engagement)["blockers"]
    return result


REPLY = {"action": "reply", "amount": "1.00", "direct": True}
UNRELIABLE = {"action": "reliability", "outcome": "unreliable"}


@pytest.mark.parametrize(
    ("entries", "paragraph", "clear"),
    [
        (
            [SENT, {**REPLY, "direct": False}],
            "paragraph 10",
            # Once accepted, this reply's different amount has to be investigated too.
            [
                {"action": "reliability", "outcome": "reliable"},
                {"action": "investigated", "outcome": "not_misstatement"},
            ],
        ),
        (
            [SENT, {"action": "no_reply"}],
            "paragraph 12",
            {"action": "alternative", "outcome": "sufficient"},
        ),
        (
            [SENT, {"action": "undelivered"}],
            "paragraphs 6(d) and 12",
            {"action": "alternative", "outcome": "sufficient"},
        ),
        (
            [SENT, REPLY],
            "paragraph 14",
            {"action": "investigated", "outcome": "not_misstatement"},
        ),
        (
            [{"action": "refused", "outcome": "reasonable", "reply_necessary": False}],
            "paragraph 8(c)",
            {"action": "alternative", "outcome": "sufficient"},
        ),
    ],
)
def test_each_sa505_block_stops_signing_until_it_is_dealt_with(
    client: TestClient,  # noqa: F811
    entries: list[dict[str, Any]],
    paragraph: str,
    clear: dict[str, Any] | list[dict[str, Any]],
) -> None:
    engagement, item = ready(client)
    steps(client, engagement, item, *entries)

    [block] = blocking(client, engagement)
    assert block.startswith("Confirmation C001:") and paragraph in block
    refused = sign(client, engagement)
    assert refused.status_code == 409 and paragraph in refused.json()["detail"]
    assert paper(client, engagement)["signatures"] == []
    printed = " ".join(pdf_text(client.get(url(engagement, "paper/pdf")).content).split())
    assert "Items that block signing" in printed

    steps(client, engagement, item, *(clear if isinstance(clear, list) else [clear]))
    assert blocking(client, engagement) == []
    assert sign(client, engagement).status_code == 201


@pytest.mark.parametrize(
    "entries",
    [
        [],
        [SENT, REPLY, {"action": "investigated", "outcome": "misstatement"}],
        [
            {
                "action": "sent",
                "control_confirmed": True,
                "request_type": "negative",
                "only_substantive": False,
            },
            {"action": "no_reply"},
        ],
    ],
    ids=["chosen", "misstatement", "silent-negative"],
)
def test_matters_without_an_approved_rule_do_not_block(
    client: TestClient,  # noqa: F811
    entries: list[dict[str, Any]],
) -> None:
    engagement, item = ready(client)
    steps(client, engagement, item, *entries)

    assert blocking(client, engagement) == []


FOLLOW_UP = {"action": "follow_up", "control_confirmed": True}
NO_REPLY = {"action": "no_reply"}
NOT_ENOUGH = {"action": "alternative", "outcome": "not_sufficient"}
ENOUGH = {"action": "alternative", "outcome": "sufficient"}


@pytest.mark.parametrize(
    ("entries", "words", "clear"),
    [
        ([SENT], "waiting or a follow-up is not evidence", REPLY),
        ([SENT, FOLLOW_UP], "follow-up is not evidence", REPLY),
        ([SENT, NO_REPLY, FOLLOW_UP], "follow-up is not evidence", REPLY),
    ],
    ids=["waiting", "follow-up", "follow-up-after-no-reply"],
)
def test_an_awaited_reply_or_weak_other_procedures_keep_signing_blocked(
    client: TestClient,  # noqa: F811
    entries: list[dict[str, Any]],
    words: str,
    clear: dict[str, Any],
) -> None:
    engagement, item = ready(client)
    steps(client, engagement, item, *entries)

    [block] = blocking(client, engagement)
    assert block.startswith("Confirmation C001:") and words in block
    refused = sign(client, engagement)
    assert refused.status_code == 409 and words in refused.json()["detail"]

    steps(client, engagement, item, clear)
    assert words not in " ".join(blocking(client, engagement))


@pytest.mark.parametrize(
    "entries",
    [
        [SENT, {**REPLY, "direct": False}, UNRELIABLE],
        [SENT, REPLY, UNRELIABLE],
    ],
    ids=["doubted-then-unreliable", "direct-then-unreliable"],
)
def test_an_unreliable_reply_blocks_until_other_evidence_is_enough(
    client: TestClient,  # noqa: F811
    entries: list[dict[str, Any]],
) -> None:
    engagement, item = ready(client)
    steps(client, engagement, item, *entries)

    [block] = blocking(client, engagement)
    assert "the reply is not reliable" in block and "paragraphs 11 and 12" in block
    refused = sign(client, engagement)
    assert refused.status_code == 409 and "not reliable" in refused.json()["detail"]

    steps(client, engagement, item, NOT_ENOUGH)
    assert "did not give enough evidence" in " ".join(blocking(client, engagement))

    steps(client, engagement, item, ENOUGH)
    assert blocking(client, engagement) == []
    assert sign(client, engagement).status_code == 201


def test_weak_other_procedures_need_the_sa705_impact_written(
    client: TestClient,  # noqa: F811
) -> None:
    engagement, item = ready(client)
    steps(client, engagement, item, SENT, NO_REPLY, NOT_ENOUGH)

    [block] = blocking(client, engagement)
    assert "did not give enough evidence" in block and "SA 705 audit report impact" in block
    assert sign(client, engagement).status_code == 409

    assert (
        write(
            client, engagement, "Possible scope limitation (made-up)", kind="sa705_impact"
        ).status_code
        == 201
    )

    assert blocking(client, engagement) == []
    assert sign(client, engagement).status_code == 201
    assert "SA 705 audit report impact Possible scope limitation (made-up)" in pdf_words(
        client, engagement, "signed"
    )


def test_a_necessary_reply_blocks_even_with_other_procedures_until_sa705_is_written(
    client: TestClient,  # noqa: F811
) -> None:
    engagement, item = ready(client)
    steps(client, engagement, item, {**SENT, "reply_necessary": True}, NO_REPLY, ENOUGH)

    [block] = blocking(client, engagement)
    assert "SA 705" in block and "marked necessary" in block
    refused = sign(client, engagement)
    assert refused.status_code == 409 and "SA 705" in refused.json()["detail"]
    assert paper(client, engagement)["signatures"] == []

    write(client, engagement, "Made-up impact", kind="sa705_impact")

    assert blocking(client, engagement) == []
    assert sign(client, engagement).status_code == 201


def test_a_book_difference_always_blocks_and_a_reason_does_not_lift_it(
    client: TestClient,  # noqa: F811
) -> None:
    engagement = engagement_with(client)
    write(client, engagement)

    [block] = blocking(client, engagement)
    assert "do not reconcile to the book balance for the current year" in block
    assert sign(client, engagement).status_code == 409

    explain(client, engagement)

    [still] = blocking(client, engagement)
    assert "A recorded reason does not lift this" in still
    assert sign(client, engagement).status_code == 409
    # Only agreement within the allowed difference lifts it.
    client.put(
        url(engagement, "settings"),
        json={"book_tolerance": "1000000", "recorded_by": "Asha Made-up"},
    )
    assert blocking(client, engagement) == []
    assert sign(client, engagement).status_code == 201


def test_a_withdrawn_choice_does_not_block(client: TestClient) -> None:  # noqa: F811
    engagement, item = ready(client)
    steps(client, engagement, item, {"action": "withdrawn"})

    assert blocking(client, engagement) == []


def test_pending_matters_need_words_as_well_as_a_tick(client: TestClient) -> None:  # noqa: F811
    engagement = engagement_with_bills(client)
    write(client, engagement)
    assert paper(client, engagement)["content"]["open_items"]

    only_tick = sign(client, engagement, evaluation="  ")
    only_words = sign(client, engagement, acknowledge_open_items=False)

    assert only_tick.status_code == 409 and "evaluation" in only_tick.json()["detail"]
    assert only_words.status_code == 409
    signed = sign(client, engagement, evaluation="None changes the conclusion (made-up)")
    assert signed.status_code == 201
    assert signed.json()["signatures"][0]["note"] == "None changes the conclusion (made-up)"
    printed = " ".join(
        pdf_text(client.get(url(engagement, "paper/pdf?version=signed")).content).split()
    )
    assert "Evaluation of pending matters: None changes the conclusion" in printed


def test_approval_with_pending_matters_needs_a_note(client: TestClient) -> None:  # noqa: F811
    engagement = engagement_with_bills(client)
    write(client, engagement)
    sign(client, engagement)

    refused = do_review(client, engagement, note="")

    assert refused.status_code == 409 and "review note" in refused.json()["detail"]
    assert do_review(client, engagement, note="Accepted").status_code == 201


def test_a_block_that_appears_after_signing_stops_approval_but_not_return(
    client: TestClient,  # noqa: F811
) -> None:
    engagement = engagement_with(client, None)
    write(client, engagement)
    assert sign(client, engagement).status_code == 201

    balance(client, engagement, "100.00")

    refused = do_review(client, engagement)
    assert refused.status_code == 409
    assert "cannot be approved" in refused.json()["detail"]
    assert do_review(client, engagement, decision="returned").status_code == 201
