"""Tests for what the stage 8 release review found (decision DEC-29)."""

from __future__ import annotations

import io
from datetime import date
from types import SimpleNamespace
from typing import Any

import pytest
from fastapi.testclient import TestClient
from pdfplumber import open as open_pdf
from sqlalchemy import Connection, text
from sqlalchemy.exc import ProgrammingError

from oak_receivables.errors import Conflict
from oak_receivables.services import confirmations, exception_responses, procedures
from oak_receivables.services import paper as paper_service
from oak_receivables.services.dates import add_months
from tests.excel import bill, workbook
from tests.test_api_operational import get
from tests.test_api_paper import (
    CARD,
    CHOICE,
    add_card,
    answer,
    ask_ai,
    attach,
    engagement_with_bills,
    paper,
    url,
    use_ai,
    write,
)
from tests.test_api_statutory import customer, full, loaded
from tests.test_api_upload import client, make, send  # noqa: F401  (client is a fixture)


@pytest.mark.parametrize("months", [6, 12, 24, 36])
def test_date_arithmetic_never_runs_past_the_calendar(months: int) -> None:
    assert add_months(date.max, months) == date.max
    assert add_months(date(9999, 1, 1), 36) == date.max
    assert add_months(date(2024, 2, 29), 12) == date(2025, 2, 28)


@pytest.mark.parametrize("column", ["Bill date", "Due date", "Transaction date"])
def test_a_far_off_date_is_refused_at_upload(client: TestClient, column: str) -> None:  # noqa: F811
    engagement = make(client)["id"]

    response = send(client, engagement, workbook([bill(**{column: date(9999, 12, 31)})], []))

    assert response.status_code == 422
    assert "after the year 2100" in response.text


def test_the_last_accepted_dates_do_not_break_any_report(client: TestClient) -> None:  # noqa: F811
    engagement = loaded(
        client,
        [full(**{"Bill date": date(2100, 12, 31), "Due date": date(2100, 12, 31)})],
        [customer("C001")],
    )

    for path in ("exceptions", "operational-ageing", "statutory-ageing", "checks", "paper"):
        assert client.get(url(engagement, path)).status_code == 200, path


@pytest.mark.parametrize("year_end", ["9999-12-31", "0001-03-31", "1899-03-31"])
def test_an_impossible_year_end_is_refused(client: TestClient, year_end: str) -> None:  # noqa: F811
    response = client.post(
        "/api/engagements",
        json={"reference": "R-X", "client_name": "C", "current_reporting_date": year_end},
    )

    assert response.status_code == 422


def test_an_ai_draft_is_dropped_if_the_paper_changed_while_it_was_written(
    client: TestClient,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    engagement = engagement_with_bills(client)
    fake = use_ai(client, monkeypatch, answer("Old draft"))
    original = fake.create

    def slow_create(**request: Any) -> Any:
        # Someone saves their own conclusion while the AI is still writing.
        write(client, engagement, "Saved meanwhile")
        return original(**request)

    fake.beta = SimpleNamespace(messages=SimpleNamespace(create=slow_create))

    response = ask_ai(client, engagement)

    assert response.status_code == 409
    assert "changed while the AI was writing" in response.json()["detail"]
    assert paper(client, engagement)["content"]["conclusion"]["body"] == "Saved meanwhile"


def test_card_versions_and_evidence_have_ceilings(
    client: TestClient,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    engagement = engagement_with_bills(client)
    card = add_card(client, engagement).json()["id"]
    monkeypatch.setattr(procedures, "MAX_CARD_VERSIONS", 2)
    monkeypatch.setattr(procedures, "MAX_EVIDENCE_BYTES_PER_ENGAGEMENT", 10)
    change = url(engagement, f"procedures/{card}/versions")

    assert client.post(change, json=CARD).status_code == 201
    assert client.post(change, json=CARD).status_code == 409
    assert attach(client, engagement, card, "a.txt", b"123456").status_code == 201
    assert attach(client, engagement, card, "b.txt", b"123456").status_code == 409


def test_texts_responses_and_confirmation_steps_have_ceilings(
    client: TestClient,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    engagement = engagement_with_bills(client)
    monkeypatch.setattr(paper_service, "MAX_TEXT_VERSIONS", 1)
    monkeypatch.setattr(exception_responses, "MAX_FLAG_RESPONSES", 1)
    monkeypatch.setattr(confirmations, "MAX_CONFIRMATION_ENTRIES", 1)

    assert [write(client, engagement).status_code for _ in range(2)] == [201, 409]

    flag = get(client, engagement, "exceptions")["exceptions"][0]
    body = {
        "bill_id": flag["bill_id"],
        "code": flag["code"],
        "status": "reviewed",
        "note": "n",
        "recorded_by": "Asha Made-up",
    }
    posted = [client.post(url(engagement, "exception-responses"), json=body) for _ in range(2)]
    assert [r.status_code for r in posted] == [201, 409]

    item = client.post(
        url(engagement, "confirmations"), json={"party_code": "C001", **CHOICE}
    ).json()["id"]
    entries = url(engagement, f"confirmations/{item}/entries")
    step = {"happened_on": date.today().isoformat(), "note": "n", "recorded_by": "Asha Made-up"}
    sent = {
        "action": "sent",
        "reply_necessary": False,
        "control_confirmed": True,
        "request_type": "positive",
    }
    first = client.post(entries, json={**step, **sent})
    second = client.post(entries, json={**step, "action": "no_reply"})
    assert (first.status_code, second.status_code) == (201, 409)


def test_a_signed_copy_that_does_not_match_its_fingerprint_is_not_used(
    client: TestClient,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    engagement = engagement_with_bills(client)
    tampered = SimpleNamespace(
        id=1,
        action="prepared",
        prepared_id=None,
        snapshot={"conclusion": "altered"},
        content_hash=paper_service.content_hash({"conclusion": "as signed"}),
    )
    monkeypatch.setattr(paper_service, "signature_rows", lambda session, engagement: [tampered])

    with pytest.raises(Conflict, match="no longer matches"):
        paper_service.signed_version(
            SimpleNamespace(scalars=lambda q: SimpleNamespace(one_or_none=lambda: engagement)),  # type: ignore[arg-type]
            engagement,  # type: ignore[arg-type]
        )


@pytest.mark.parametrize("table", ["engagement", "period", "party", "upload", "bill"])
def test_the_app_account_cannot_change_saved_source_records(
    app_connection: Connection, table: str
) -> None:
    column = {"engagement": "client_name", "period": "kind", "party": "name"}.get(
        table, "id" if table == "bill" else "file_name"
    )
    with pytest.raises(ProgrammingError) as caught:
        # Table and column names come only from the list above.
        app_connection.execute(text(f"UPDATE {table} SET {column} = {column}"))  # noqa: S608

    assert getattr(caught.value.orig, "sqlstate", None) == "42501"


def test_pending_matters_are_listed_once_on_the_first_page_of_the_pdf(client: TestClient) -> None:  # noqa: F811
    engagement = engagement_with_bills(client)

    data = client.get(url(engagement, "paper/pdf")).content

    with open_pdf(io.BytesIO(data)) as document:
        first = document.pages[0].extract_text() or ""
    assert "Pending matters" in first
    assert "- No scope has been written" in first
    # The same list is not printed a second time above section 1.
    assert first.count("- No report date is recorded") == 1


def test_reading_the_paper_holds_the_engagement_still(client: TestClient) -> None:  # noqa: F811
    # The shared hold works with the rights the app account has left.
    assert paper(client, engagement_with_bills(client))["state"] == "draft"
