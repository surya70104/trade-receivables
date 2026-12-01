"""The AI draft written on this computer (DEC-37). The model itself is replaced by fixed
answers here; its checks and what it is told are what is tested."""

from __future__ import annotations

import io
import json
import urllib.error
import urllib.request
from typing import Any

import pytest
from fastapi.testclient import TestClient

from oak_receivables.errors import AiUnavailable
from oak_receivables.services import ai_draft, local_ai
from tests.test_api_paper import engagement_with_bills, paper, pdf_text, url, write
from tests.test_api_upload import client  # noqa: F401  (client is a fixture)


def follow(statements: str, seed: int) -> str:
    """A model that does exactly as asked: one sentence for each statement."""
    return statements


def ask_draft(client: TestClient, engagement: str, **changes: Any) -> Any:  # noqa: F811
    body = {"requested_by": "Asha Made-up", "confirm_send": True, **changes}
    return client.post(url(engagement, "paper/ai-draft"), json=body)


def told_for(client: TestClient, engagement: str) -> list[local_ai.Point]:  # noqa: F811
    return local_ai.points(ai_draft.figures(paper(client, engagement)["content"]))


def test_the_local_ai_is_the_one_set_and_needs_no_key(client: TestClient) -> None:  # noqa: F811
    engagement = engagement_with_bills(client)

    ai = paper(client, engagement)["ai"]

    assert ai == {"provider": "local", "available": True, "model": "llama3.2:3b", "reason": None}


def test_the_model_is_given_no_number_and_nothing_private(client: TestClient) -> None:  # noqa: F811
    engagement = engagement_with_bills(client)
    write(client, engagement, "SecretScope", kind="scope")

    preview = client.get(url(engagement, "paper/ai-preview")).json()

    given = " ".join(preview["data"]["given_to_the_ai"])
    assert given and not local_ai.NUMBERS.search(given.replace("Schedule III", "Schedule"))
    for private in ("Secret", "C001", "Made-up", "Zebra"):
        assert private not in json.dumps(preview["data"])


def test_a_draft_holds_the_overview_and_the_apps_own_figures(
    client: TestClient,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    engagement = engagement_with_bills(client)
    sent: list[str] = []

    def model(statements: str, seed: int) -> str:
        sent.append(statements)
        return statements

    monkeypatch.setattr(local_ai, "ask", model)
    preview = client.get(url(engagement, "paper/ai-preview")).json()["data"]

    response = ask_draft(client, engagement)

    assert response.status_code == 201, response.text
    saved = response.json()["content"]["conclusion"]
    assert (saved["source"], saved["model"]) == ("ai", "llama3.2:3b")
    assert sent == ["\n".join(preview["given_to_the_ai"])]
    assert "It can be wrong: check it." in saved["body"]
    for line in preview["added_by_the_app_not_the_ai"]:
        assert f"- {line}" in saved["body"]
    printed = pdf_text(client.get(url(engagement, "paper/pdf")).content)
    assert "AI DRAFT" in printed and "Drafted with AI (llama3.2:3b)" in " ".join(printed.split())


def test_nothing_is_written_without_the_tick(
    client: TestClient,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    engagement = engagement_with_bills(client)
    monkeypatch.setattr(local_ai, "ask", follow)

    assert ask_draft(client, engagement, confirm_send=False).status_code == 409
    assert paper(client, engagement)["content"]["conclusion"] is None


def test_a_wrong_overview_saves_nothing_after_every_attempt(
    client: TestClient,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    engagement = engagement_with_bills(client)
    seeds: list[int] = []

    def model(statements: str, seed: int) -> str:
        seeds.append(seed)
        return "The total is 500000 and everything is fine."

    monkeypatch.setattr(local_ai, "ask", model)

    response = ask_draft(client, engagement)

    assert response.status_code == 502
    assert "nothing was saved" in response.json()["detail"]
    assert seeds == [1, 2, 3, 4, 5]
    assert paper(client, engagement)["content"]["conclusion"] is None


def test_a_later_attempt_that_passes_is_used(
    client: TestClient,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    engagement = engagement_with_bills(client)
    monkeypatch.setattr(
        local_ai, "ask", lambda statements, seed: statements if seed == 3 else "Wrong."
    )

    assert ask_draft(client, engagement).status_code == 201


# ---- the checks on their own ------------------------------------------------

TOLD = [
    local_ai.Point(
        "For the current year, the bills do not match the book balance.",
        r"book balance|books",
        True,
    ),
    local_ai.Point("Some warnings about bills have no response.", r"warnings?", True),
    local_ai.Point(
        "The chosen customer confirmations are finished in the app.", r"confirm\w*", False
    ),
]
GOOD = (
    "The current year's bills do not match the book balance.\n"
    "Some bill warnings have not been answered.\n"
    "The chosen customer confirmations are complete in the app."
)


def test_a_faithful_overview_passes_with_or_without_list_dashes() -> None:
    assert local_ai.refusal(GOOD, TOLD) is None
    assert local_ai.refusal("- " + GOOD.replace("\n", "\n- "), TOLD) is None


@pytest.mark.parametrize(
    ("old", "new", "why"),
    [
        # Fine turned into unfinished: seen from the real model before these checks.
        ("are complete in the app.", "are complete, but some work remains.", "reverse"),
        ("do not match the book balance.", "match the book balance.", "reverse"),
        ("have not been answered.", "have all been answered.", "reverse"),
        ("Some bill warnings", "All bill warnings", "all where"),
        ("customer confirmations are complete", "customer checks are complete", "not about"),
        ("are complete in the app.", "are mostly complete in the app.", "only part"),
        ("the book balance.", "the book balance of 5,25,000.", "number"),
        ("the book balance.", "the book balance by twenty rupees.", "number"),
        ("are complete in the app.", "are complete and give a true and fair view.", "claim"),
        ("have not been answered.", "have not been answered so make a provision.", "claim"),
        ("\nSome bill warnings have not been answered.", "", "one line for each"),
        ("balance.\n", "balance.\nHere is more.\n", "one line for each"),
        ("have not been answered.", "have not been answered. Pay soon.", "plain sentence"),
    ],
)
def test_an_unfaithful_overview_is_refused(old: str, new: str, why: str) -> None:
    assert GOOD.count(old) == 1

    reason = local_ai.refusal(GOOD.replace(old, new), TOLD)

    assert reason is not None and why in reason


def test_further_may_not_be_added_to_a_no_statement() -> None:
    told = [local_ai.Point("No customer is chosen for confirmation.", r"confirm\w*", True)]

    assert local_ai.refusal("No customer has been selected for confirmation.", told) is None
    assert local_ai.refusal("No customer is chosen for further confirmation.", told)
    assert local_ai.refusal("No customer is ever chosen for confirmation.", told)
    assert local_ai.refusal("No customer is never chosen for confirmation.", told)


# ---- talking to the model ---------------------------------------------------


class Opener:
    def __init__(self, reply: Any) -> None:
        self.reply = reply
        self.asked: list[urllib.request.Request] = []

    def open(self, request: urllib.request.Request, timeout: float) -> Any:
        self.asked.append(request)
        if isinstance(self.reply, Exception):
            raise self.reply
        return io.BytesIO(self.reply)


def use_opener(monkeypatch: pytest.MonkeyPatch, reply: Any) -> Opener:
    opener = Opener(reply)
    monkeypatch.setattr(urllib.request, "build_opener", lambda *handlers: opener)
    return opener


def test_it_only_talks_to_this_computer_and_uses_the_processor(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    opener = use_opener(
        monkeypatch, json.dumps({"done_reason": "stop", "message": {"content": " Hi. "}}).encode()
    )

    assert local_ai.ask("A statement.", 2) == "Hi."

    [request] = opener.asked
    assert request.full_url == "http://127.0.0.1:11434/api/chat"
    assert isinstance(request.data, bytes)
    body = json.loads(request.data)
    assert (body["model"], body["options"]["num_gpu"], body["options"]["seed"]) == (
        "llama3.2:3b",
        0,
        2,
    )


@pytest.mark.parametrize(
    ("reply", "words"),
    [
        (urllib.error.URLError("refused"), "Ollama is running"),
        (TimeoutError(), "Ollama is running"),
        (urllib.error.HTTPError("u", 404, "no", None, None), "not installed"),  # type: ignore[arg-type]
        (urllib.error.HTTPError("u", 500, "no", None, None), "status 500"),  # type: ignore[arg-type]
        (b"not json", "could not be read"),
        (b'{"done_reason": "length", "message": {"content": "cut"}}', "did not finish"),
        (b'{"done_reason": "stop", "message": {}}', "could not be read"),
    ],
)
def test_a_failed_answer_is_reported_in_plain_words(
    monkeypatch: pytest.MonkeyPatch, reply: Any, words: str
) -> None:
    use_opener(monkeypatch, reply)

    with pytest.raises(AiUnavailable, match=words):
        local_ai.ask("A statement.", 1)


# ---- faults found in a real draft -------------------------------------------


def made_figures(responses: dict[str, int], information: int, statuses: dict[str, int]) -> Any:
    """Made-up figures in the shape the module gives the AI service."""
    return {
        "years": [],
        "schedule_iii_totals": [],
        "largest_customer_shares_percent": [],
        "exception_flags": {"responses": responses, "information_without_response": information},
        "confirmations": {"customers": 4, "chosen": 1, "needing_work": 1, "by_status": statuses},
        "procedure_cards_by_outcome": {},
        "open_items": [],
    }


def test_the_app_states_a_recorded_misstatement_itself() -> None:
    data = made_figures({"none": 1}, 0, {"misstatement": 1})

    draft = local_ai.compose("Made-up overview.", data)

    assert draft.startswith("Important, written by the app: a misstatement is recorded")
    assert "- Confirmations with a recorded misstatement: 1." in draft
    clean = local_ai.compose("Made-up overview.", made_figures({"none": 1}, 0, {"agrees": 1}))
    assert "misstatement" not in clean


@pytest.mark.parametrize(
    ("responses", "statement"),
    [
        ({"none": 20}, "No warning about the bills has a response."),
        ({"none": 3, "noted": 2}, "Some warnings about bills have no response."),
        ({"noted": 2}, "All warnings about bills have a response."),
    ],
)
def test_the_ai_is_told_whether_some_or_no_warnings_are_answered(
    responses: dict[str, int], statement: str
) -> None:
    told = [p.text for p in local_ai.points(made_figures(responses, 0, {}))]

    assert statement in told


@pytest.mark.parametrize(
    "sentence",
    [
        "Some warnings about the bills have no response.",
        "Not all warnings about the bills have a response.",
        "All warnings about the bills have a response.",
        "Warnings about the bills are mostly not answered.",
    ],
)
def test_no_warning_answered_may_not_be_weakened(sentence: str) -> None:
    told = [local_ai.Point("No warning about the bills has a response.", r"warnings?", True)]

    assert local_ai.refusal(sentence, told)
    assert local_ai.refusal("No warning about the bills has been answered.", told) is None


def test_the_two_warning_counts_are_explained() -> None:
    lines = local_ai.figure_lines(made_figures({"none": 20}, 6, {}))

    assert (
        "Warnings about bills: 20; with no response: 20 (14 counted as pending; 6 for "
        "information only, not counted as pending)."
    ) in lines
    plain = local_ai.figure_lines(made_figures({"none": 2}, 0, {}))
    assert "Warnings about bills: 2; with no response: 2." in plain
