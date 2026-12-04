"""Procedure cards, evidence, the working paper, sign-off, the AI draft and the PDF, against
the test database as the app role. No real AI service is ever called."""

from __future__ import annotations

import io
import json
import uuid
from types import SimpleNamespace
from typing import Any

import anthropic
import pytest
from fastapi.testclient import TestClient
from pdfplumber import open as open_pdf
from pydantic import SecretStr
from sqlalchemy import Connection, text
from sqlalchemy.exc import IntegrityError, ProgrammingError

from oak_receivables.services import ai_draft, paper_pdf
from tests.test_api_operational import get
from tests.test_api_statutory import customer, full, loaded
from tests.test_api_upload import client, make  # noqa: F401  (client is a fixture)

SECRET_NAME = "Zebra Confidential Traders"
FAKE_KEY = "test-key-not-real"


def engagement_with_bills(client: TestClient) -> str:  # noqa: F811
    return loaded(
        client,
        [
            full(Amount=500, Bill_number="SECRETBILL-1"),
            full(Customer_code="SECRETCODE9", Amount=-100, Bill_number="B"),
        ],
        [customer("C001", Customer_name=SECRET_NAME, Classification="SecretClass")],
    )


def url(engagement: str, path: str) -> str:
    return f"/api/engagements/{engagement}/{path}"


CARD = {
    "title": "Agree ledger to bills",
    "objective": "Check the bill list is complete",
    "work_done": "Compared totals",
    "outcome": "no_exception",
    "done_by": "Asha Made-up",
    "test_date": "2026-04-05",
    "evidence_examined": "Made-up ledger extract",
    "standard": "SA 500 (made-up)",
}
CHOICE = {
    "selection_reason": "Largest balance",
    "selection_method": "Picked by value",
    "recorded_by": "Asha Made-up",
}


def add_card(client: TestClient, engagement: str, **changes: Any) -> Any:  # noqa: F811
    return client.post(url(engagement, "procedures"), json={**CARD, **changes})


def attach(
    client: TestClient,  # noqa: F811
    engagement: str,
    card: str,
    name: str,
    data: bytes,
    who: str = "Asha",
) -> Any:
    return client.post(
        url(engagement, f"procedures/{card}/evidence"),
        files={"file": (name, data)},
        data={"added_by": who},
    )


def paper(client: TestClient, engagement: str) -> Any:  # noqa: F811
    return get(client, engagement, "paper")


def write(
    client: TestClient,  # noqa: F811
    engagement: str,
    body: str = "Made-up conclusion",
    kind: str = "conclusion",
) -> Any:
    return client.post(
        url(engagement, "paper/texts"),
        json={"kind": kind, "body": body, "saved_by": "Asha Made-up"},
    )


def sign(client: TestClient, engagement: str, **changes: Any) -> Any:  # noqa: F811
    body = {
        "name": "Asha Made-up",
        "content_hash": paper(client, engagement)["content_hash"],
        "confirm": True,
        "acknowledge_open_items": True,
        "evaluation": "Pending matters considered (made-up)",
    }
    return client.post(url(engagement, "paper/sign"), json={**body, **changes})


def do_review(client: TestClient, engagement: str, **changes: Any) -> Any:  # noqa: F811
    body = {
        "prepared_id": paper(client, engagement)["signatures"][0]["id"],
        "name": "Ravi Made-up",
        "decision": "approved",
        "confirm": True,
        "note": "Pending matters reviewed (made-up)",
        "reviewed": "The signed PDF and the cards (made-up)",
    }
    return client.post(url(engagement, "paper/review"), json={**body, **changes})


def signed(client: TestClient) -> str:  # noqa: F811
    engagement = engagement_with_bills(client)
    write(client, engagement)
    response = sign(client, engagement)
    assert response.status_code == 201, response.text
    return engagement


def pdf_text(data: bytes) -> str:
    with open_pdf(io.BytesIO(data)) as document:
        return "\n".join(page.extract_text() or "" for page in document.pages)


# ---- procedure cards and evidence ------------------------------------------


def test_cards_are_numbered_and_changes_keep_history(client: TestClient) -> None:  # noqa: F811
    engagement = engagement_with_bills(client)

    first = add_card(client, engagement).json()
    second = add_card(client, engagement, title="Second").json()
    changed = client.post(
        url(engagement, f"procedures/{first['id']}/versions"),
        json={**CARD, "outcome": "exception", "finding": "One bill missing"},
    ).json()

    assert (first["number"], second["number"]) == (1, 2)
    assert changed["current"]["finding"] == "One bill missing"
    assert [v["outcome"] for v in changed["history"]] == ["exception", "no_exception"]
    assert len(get(client, engagement, "procedures")["procedures"]) == 2


@pytest.mark.parametrize(
    "changes",
    [
        {"title": " "},
        {"done_by": ""},
        {"outcome": "passed"},
        {"outcome": "exception"},
        {"work_done": "a\x00b"},
        {"title": "x" * 201},
        {"extra": 1},
    ],
)
def test_incomplete_cards_are_refused(client: TestClient, changes: dict[str, Any]) -> None:  # noqa: F811
    engagement = engagement_with_bills(client)

    assert add_card(client, engagement, **changes).status_code == 422
    assert get(client, engagement, "procedures")["procedures"] == []


def test_evidence_is_kept_byte_for_byte_and_downloaded_as_a_file(
    client: TestClient,  # noqa: F811
) -> None:
    engagement = engagement_with_bills(client)
    card = add_card(client, engagement).json()["id"]
    data = b"%PDF-1.4\nmade-up evidence\x00\xff"

    saved = attach(client, engagement, card, "..\\..\\letter.pdf", data)

    assert saved.status_code == 201, saved.text
    file = saved.json()["evidence"][0]
    assert (file["file_name"], file["size"], file["added_by"]) == ("letter.pdf", len(data), "Asha")
    back = client.get(url(engagement, f"evidence/{file['id']}"))
    assert back.content == data
    assert back.headers["content-type"] == "application/octet-stream"
    assert back.headers["content-disposition"].startswith("attachment;")
    assert back.headers["x-content-type-options"] == "nosniff"


@pytest.mark.parametrize(
    ("name", "data"),
    [
        ("virus.exe", b"MZ"),
        ("page.html", b"<script>"),
        ("fake.pdf", b"not a pdf"),
        ("empty.txt", b""),
        ("binary.txt", b"a\x00b"),
        ("latin.csv", b"\xff\xfe\xfa"),
        ("big.txt", b"a" * (5 * 1024 * 1024 + 1)),
        ("noending", b"%PDF-"),
    ],
)
def test_unsafe_or_wrong_files_are_refused(client: TestClient, name: str, data: bytes) -> None:  # noqa: F811
    engagement = engagement_with_bills(client)
    card = add_card(client, engagement).json()["id"]

    response = attach(client, engagement, card, name, data)

    assert response.status_code == 400, response.text
    assert get(client, engagement, "procedures")["procedures"][0]["evidence"] == []


def test_one_engagement_cannot_reach_anothers_cards_or_files(
    client: TestClient,  # noqa: F811
) -> None:
    mine = engagement_with_bills(client)
    theirs = engagement_with_bills(client)
    card = add_card(client, theirs).json()["id"]
    file = attach(client, theirs, card, "a.txt", b"x").json()["evidence"][0]["id"]

    assert client.post(url(mine, f"procedures/{card}/versions"), json=CARD).status_code == 404
    assert attach(client, mine, card, "b.txt", b"x").status_code == 404
    assert client.get(url(mine, f"evidence/{file}")).status_code == 404


# ---- the paper -------------------------------------------------------------


def test_the_paper_has_eleven_sections_from_saved_data(client: TestClient) -> None:  # noqa: F811
    engagement = engagement_with_bills(client)
    add_card(client, engagement)

    result = paper(client, engagement)

    content = result["content"]
    assert len(content["sections"]) == 11
    assert result["state"] == "draft"
    assert result["blockers"] == ["No conclusion has been saved."]
    assert len(content["register"]["current"]) == 2
    assert content["header"]["client_name"] == "Made-up Client"
    assert content["tie_out"] == get(client, engagement, "checks")
    assert content["ageing"]["statutory"] == get(client, engagement, "statutory-ageing")
    assert content["exceptions"]["items"] == get(client, engagement, "exceptions")["exceptions"]
    assert content["procedures"][0]["current"]["title"] == CARD["title"]
    assert "section 41(1)" in content["not_decided"]
    assert "No customer is chosen for confirmation" in content["open_items"]
    # The AI on this computer needs no key (DEC-37).
    assert (result["ai"]["provider"], result["ai"]["available"]) == ("local", True)


def test_the_same_data_gives_the_same_fingerprint(client: TestClient) -> None:  # noqa: F811
    engagement = engagement_with_bills(client)

    first = paper(client, engagement)["content_hash"]

    assert paper(client, engagement)["content_hash"] == first
    write(client, engagement, "Scope text", kind="scope")
    assert paper(client, engagement)["content_hash"] != first


# ---- sign-off --------------------------------------------------------------


def test_signing_needs_bills_and_a_conclusion(client: TestClient) -> None:  # noqa: F811
    empty = make(client)["id"]
    engagement = engagement_with_bills(client)

    assert "No bills" in sign(client, empty).json()["detail"]
    assert "No conclusion" in sign(client, engagement).json()["detail"]


@pytest.mark.parametrize(
    ("changes", "words"),
    [
        ({"confirm": False}, "confirm"),
        ({"acknowledge_open_items": False}, "unfinished items"),
        ({"content_hash": "0" * 64}, "changed since you opened it"),
    ],
)
def test_signing_needs_confirmation_of_what_was_read(
    client: TestClient,  # noqa: F811
    changes: dict[str, Any],
    words: str,
) -> None:
    engagement = engagement_with_bills(client)
    write(client, engagement)

    response = sign(client, engagement, **changes)

    assert response.status_code == 409
    assert words in response.json()["detail"]
    assert paper(client, engagement)["signatures"] == []


def test_a_signature_says_the_identity_was_not_checked(client: TestClient) -> None:  # noqa: F811
    engagement = signed(client)

    result = paper(client, engagement)

    assert result["state"] == "signed"
    assert result["signatures"][0]["identity"] == "Name typed, identity not checked"
    assert sign(client, engagement).status_code == 409


def test_a_different_typed_name_can_approve(client: TestClient) -> None:  # noqa: F811
    engagement = signed(client)

    response = do_review(client, engagement)

    assert response.status_code == 201, response.text
    assert response.json()["state"] == "approved"
    assert do_review(client, engagement).status_code == 409


@pytest.mark.parametrize("name", ["Asha Made-up", "  asha   made-UP "])
def test_the_preparers_name_cannot_review(client: TestClient, name: str) -> None:  # noqa: F811
    engagement = signed(client)

    response = do_review(client, engagement, name=name)

    assert response.status_code == 409
    assert "must differ" in response.json()["detail"]


def test_returning_needs_a_reason_then_the_preparer_signs_again(
    client: TestClient,  # noqa: F811
) -> None:
    engagement = signed(client)

    assert do_review(client, engagement, decision="returned", note="").status_code == 422
    returned = do_review(client, engagement, decision="returned", note="Add the scope")

    assert returned.json()["state"] == "returned"
    write(client, engagement, "Scope", kind="scope")
    assert sign(client, engagement).json()["state"] == "signed"


def test_a_change_after_signing_blocks_approval_but_keeps_the_signed_copy(
    client: TestClient,  # noqa: F811
) -> None:
    engagement = signed(client)
    write(client, engagement, "A different conclusion")

    assert paper(client, engagement)["state"] == "changed_since_signed"
    response = do_review(client, engagement)

    assert response.status_code == 409
    assert "sign it again" in response.json()["detail"]
    old = pdf_text(client.get(url(engagement, "paper/pdf?version=signed")).content)
    assert "Made-up conclusion" in old and "A different conclusion" not in old
    returned = do_review(client, engagement, decision="returned", note="Changed")
    assert returned.status_code == 201


def test_a_change_after_approval_is_refused_because_the_paper_is_locked(
    client: TestClient,  # noqa: F811
) -> None:
    engagement = signed(client)
    do_review(client, engagement)

    refused = add_card(client, engagement)

    assert refused.status_code == 409 and "locked" in refused.json()["detail"]
    assert paper(client, engagement)["state"] == "approved"


# ---- PDF -------------------------------------------------------------------


def test_the_pdf_draft_has_every_section_and_says_it_is_not_signed(
    client: TestClient,  # noqa: F811
) -> None:
    engagement = engagement_with_bills(client)
    add_card(client, engagement)
    write(client, engagement, "Line one\nLine two")
    client.post(url(engagement, "confirmations"), json={"party_code": "C001", **CHOICE})

    response = client.get(url(engagement, "paper/pdf"))

    assert response.status_code == 200, response.text
    assert response.content.startswith(b"%PDF-")
    words = pdf_text(response.content)
    assert "DRAFT - NOT SIGNED" in words and "PROVISIONAL" in words
    for number, name in enumerate(paper(client, engagement)["content"]["sections"], 1):
        assert f"{number}. {name}" in words
    assert SECRET_NAME in words and "Rs 500.00" in words


def test_the_signed_pdf_names_who_signed(client: TestClient) -> None:  # noqa: F811
    engagement = signed(client)
    assert client.get(url(engagement, "paper/pdf?version=signed")).status_code == 200
    do_review(client, engagement, note="Seen")

    words = pdf_text(client.get(url(engagement, "paper/pdf?version=signed")).content)

    assert "Signed and approved (typed names, identity not checked)" in words
    assert "Asha Made-up (Name typed, identity not checked)" in words
    assert "Ravi Made-up" in words and "DRAFT - NOT SIGNED" not in words


def test_the_signed_copy_prints_in_the_same_order_as_the_draft(
    client: TestClient,  # noqa: F811
) -> None:
    engagement = loaded(
        client,
        [full(Amount=500), full(Amount=70, Bill_number="OLD", Period="prior")],
        [customer("C001")],
    )
    item = client.post(url(engagement, "confirmations"), json={"party_code": "C001", **CHOICE})
    assert item.status_code == 201
    write(client, engagement)
    draft = pdf_text(client.get(url(engagement, "paper/pdf")).content)
    sign(client, engagement)

    saved = pdf_text(client.get(url(engagement, "paper/pdf?version=signed")).content)

    for words in (draft, saved):
        register = words[words.index("9. Underlying register") :]
        assert register.index("Current year: 1 bill") < register.index("Previous year: 1 bill")
        assert "1 bills" not in words
        assert "Chosen, not sent" in words

    # From the total checks to the end, signing changes nothing that is printed.
    def body(words: str) -> list[str]:
        lines = words[words.index("4. Total checks") :].splitlines()
        return [line for line in lines if not line.startswith(("DRAFT", "Signed", "PROVISIONAL"))]

    assert body(saved) == body(draft)


def test_there_is_no_signed_pdf_before_signing(client: TestClient) -> None:  # noqa: F811
    engagement = engagement_with_bills(client)

    assert client.get(url(engagement, "paper/pdf?version=signed")).status_code == 404


def test_typed_markup_is_printed_as_text_and_long_notes_fit(client: TestClient) -> None:  # noqa: F811
    engagement = engagement_with_bills(client)
    attack = '<img src="C:/Windows/win.ini"/> <b>bold & "quoted"'
    add_card(client, engagement, title=attack, work_done="word " * 990, objective="\n" * 5 + "x")
    write(client, engagement, "Long\n" * 1500)

    response = client.get(url(engagement, "paper/pdf"))

    assert response.status_code == 200, response.text
    assert '<img src="C:/Windows/win.ini"/>' in pdf_text(response.content)


def test_unprintable_characters_are_declared(client: TestClient) -> None:  # noqa: F811
    engagement = engagement_with_bills(client)
    write(client, engagement, "Symbol \U0001f600 here")

    words = pdf_text(client.get(url(engagement, "paper/pdf")).content)

    assert "Some characters could not be printed" in words


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("0.00", "Rs 0.00"),
        ("-1500.50", "-Rs 1,500.50"),
        ("12345678.00", "Rs 1,23,45,678.00"),
        (None, "-"),
    ],
)
def test_pdf_money_keeps_every_paisa(value: str | None, expected: str) -> None:
    assert paper_pdf.money(value) == expected


# ---- the AI draft ----------------------------------------------------------


class FakeClaude:
    """Stands in for the Claude library; keeps what it was asked."""

    def __init__(self, answer: Any) -> None:
        self.answer = answer
        self.asked: dict[str, Any] = {}
        self.beta = SimpleNamespace(messages=SimpleNamespace(create=self.create))

    def create(self, **request: Any) -> Any:
        self.asked = request
        if isinstance(self.answer, Exception):
            raise self.answer
        return self.answer


def answer(words: str = "Draft from figures.", stop: str = "end_turn") -> Any:
    return SimpleNamespace(
        stop_reason=stop,
        model="claude-opus-5-5",
        content=[
            SimpleNamespace(type="thinking", thinking=""),
            SimpleNamespace(type="text", text=words),
        ],
    )


def use_claude(client: TestClient) -> None:  # noqa: F811
    client.app.state.settings.ai_provider = "claude"  # type: ignore[attr-defined]


def use_ai(
    client: TestClient,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
    reply: Any,
) -> FakeClaude:
    fake = FakeClaude(reply)
    monkeypatch.setattr(ai_draft, "make_client", lambda key: fake)
    use_claude(client)
    client.app.state.settings.anthropic_api_key = SecretStr(FAKE_KEY)  # type: ignore[attr-defined]
    return fake


def ask_ai(client: TestClient, engagement: str, **changes: Any) -> Any:  # noqa: F811
    body = {"requested_by": "Asha Made-up", "confirm_send": True, **changes}
    return client.post(url(engagement, "paper/ai-draft"), json=body)


def test_the_ai_is_off_without_a_key(client: TestClient) -> None:  # noqa: F811
    use_claude(client)
    engagement = engagement_with_bills(client)

    response = ask_ai(client, engagement)

    assert response.status_code == 409
    assert "no Claude API key" in response.json()["detail"]
    assert paper(client, engagement)["content"]["conclusion"] is None


def test_nothing_private_is_in_what_the_ai_would_get(client: TestClient) -> None:  # noqa: F811
    engagement = engagement_with_bills(client)
    add_card(client, engagement, title="SecretCard", finding="SecretFinding", outcome="exception")
    write(client, engagement, "SecretScope", kind="scope")
    write(client, engagement, "SecretConclusion")
    client.post(url(engagement, "confirmations"), json={"party_code": "C001", **CHOICE})
    card = get(client, engagement, "procedures")["procedures"][0]["id"]
    attach(client, engagement, card, "SecretFile.txt", b"SecretBytes", "SecretPerson")

    use_claude(client)
    preview = get(client, engagement, "paper/ai-preview")

    sent = json.dumps(preview["data"]) + preview["instructions"]
    header = paper(client, engagement)["content"]["header"]
    for private in (
        "Secret",
        "SECRET",
        "Zebra",
        "C001",
        "Asha",
        "Made-up",
        header["reference"],
        header["id"],
    ):
        assert private not in sent
    assert preview["data"]["procedure_cards_by_outcome"] == {"exception": 1}


def test_the_ai_gets_exactly_the_previewed_figures(
    client: TestClient,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    engagement = engagement_with_bills(client)
    fake = use_ai(client, monkeypatch, answer())
    preview = get(client, engagement, "paper/ai-preview")

    response = ask_ai(client, engagement)

    assert response.status_code == 201, response.text
    assert json.loads(fake.asked["messages"][0]["content"]) == preview["data"]
    assert fake.asked["system"] == preview["instructions"]
    assert (fake.asked["model"], fake.asked["fallbacks"]) == ("claude-opus-5-5", "default")
    saved = response.json()["content"]["conclusion"]
    assert (saved["source"], saved["body"], saved["model"]) == (
        "ai",
        "Draft from figures.",
        "claude-opus-5-5",
    )
    assert "AI DRAFT" in pdf_text(client.get(url(engagement, "paper/pdf")).content)
    # The auditor's edit replaces it as the auditor's own text.
    edited = write(client, engagement, "Edited").json()["content"]["conclusion"]
    assert (edited["source"], edited["model"]) == ("auditor", None)


def test_the_ai_is_not_called_without_permission_to_send(
    client: TestClient,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    engagement = engagement_with_bills(client)
    fake = use_ai(client, monkeypatch, answer())

    assert ask_ai(client, engagement, confirm_send=False).status_code == 409
    assert fake.asked == {}


def status_error(kind: type[anthropic.APIStatusError], status: int) -> Exception:
    error = kind.__new__(kind)
    Exception.__init__(error, f"secret detail with {FAKE_KEY}")
    error.status_code = status
    return error


@pytest.mark.parametrize(
    "reply",
    [
        answer(stop="refusal"),
        answer(stop="max_tokens"),
        answer(words="   "),
        status_error(anthropic.AuthenticationError, 401),
        status_error(anthropic.RateLimitError, 429),
        status_error(anthropic.InternalServerError, 500),
        anthropic.APIConnectionError.__new__(anthropic.APIConnectionError),
    ],
)
def test_a_failed_ai_answer_saves_nothing_and_leaks_nothing(
    client: TestClient,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
    reply: Any,
) -> None:
    engagement = engagement_with_bills(client)
    use_ai(client, monkeypatch, reply)

    response = ask_ai(client, engagement)

    assert response.status_code == 502, response.text
    assert FAKE_KEY not in response.text and "secret detail" not in response.text
    assert paper(client, engagement)["content"]["conclusion"] is None


def test_the_key_is_never_returned(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: F811
    engagement = engagement_with_bills(client)
    use_ai(client, monkeypatch, answer())

    for path in ("paper", "paper/ai-preview"):
        assert FAKE_KEY not in client.get(url(engagement, path)).text


# ---- database rules ---------------------------------------------------------

TABLES = (
    "procedure_card",
    "procedure_version",
    "evidence_file",
    "paper_text",
    "paper_signature",
)


@pytest.mark.parametrize("table", TABLES)
@pytest.mark.parametrize("verb", ["UPDATE {} SET created_at = now()", "DELETE FROM {}"])
def test_the_app_role_cannot_change_or_delete_the_paper_records(
    app_connection: Connection, table: str, verb: str
) -> None:
    with pytest.raises(ProgrammingError) as caught:
        app_connection.execute(text(verb.format(table)))

    assert getattr(caught.value.orig, "sqlstate", None) == "42501"


@pytest.mark.parametrize(
    ("columns", "rule"),
    [
        ({"action": "prepared"}, "shape_valid"),
        ({"action": "approved"}, "shape_valid"),
        ({"action": "signed", "snapshot": "{}"}, "action_valid"),
        ({"action": "prepared", "snapshot": "{}", "name": " "}, "name_valid"),
        ({"action": "prepared", "snapshot": "{}", "content_hash": "abc"}, "hash_valid"),
    ],
)
def test_the_database_refuses_odd_signatures(
    owner_connection: Connection, columns: dict[str, Any], rule: str
) -> None:
    from tests.test_db_rules import make_engagement

    values = {
        "engagement_id": make_engagement(owner_connection)["engagement"],
        "name": "n",
        "note": "",
        "content_hash": "a" * 64,
        **columns,
    }
    names = ", ".join(values)
    marks = ", ".join(f":{name}" for name in values)
    # The column names come from this file's own list above, never from outside.
    statement = f"INSERT INTO paper_signature ({names}) VALUES ({marks})"  # noqa: S608

    with pytest.raises(IntegrityError, match=f"ck_paper_signature_{rule}"):
        owner_connection.execute(text(statement), values)


def test_an_unknown_engagement_has_no_paper(client: TestClient) -> None:  # noqa: F811
    assert client.get(url(str(uuid.uuid4()), "paper")).status_code == 404
