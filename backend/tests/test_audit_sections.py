"""DEC-45: the planning and completion sections. Recorded and checked for completeness only."""

from __future__ import annotations

from typing import Any

from fastapi.testclient import TestClient
from sqlalchemy import Connection, text

from tests.test_api_paper import engagement_with_bills, paper, pdf_text, url
from tests.test_api_upload import client  # noqa: F401  (client is a fixture)

WHO = "Asha Made-up"
ACCEPTANCE = {
    "client_status": "new",
    "previous_auditor": "yes",
    "independence": "yes",
    "integrity_concern": "no",
    "competence": "yes",
    "threats": "None",
    "decision": "accept",
    "approved_by": "Partner Made-up",
    "decision_date": "2026-04-01",
}
MATERIALITY = {
    "benchmark": "revenue",
    "benchmark_amount": "10000000.00",
    "percentage": "1",
    "overall": "100000",
    "performance": "75000.00",
    "trivial": "5000",
    "reasons": "Revenue is the main measure for users. Made-up.",
}


def save(
    client: TestClient,  # noqa: F811
    engagement: str,
    key: str,
    answers: dict[str, Any],
    status: str = "done",
) -> Any:
    return client.post(
        url(engagement, f"audit-sections/{key}"),
        json={"answers": answers, "status": status, "recorded_by": WHO},
    )


def section(client: TestClient, engagement: str, key: str) -> dict[str, Any]:  # noqa: F811
    listed = client.get(url(engagement, "audit-sections")).json()["sections"]
    found: dict[str, Any] = next(s for s in listed if s["key"] == key)
    return found


def test_seven_sections_in_two_phases_start_not_started(client: TestClient) -> None:  # noqa: F811
    engagement = engagement_with_bills(client)

    listed = client.get(url(engagement, "audit-sections")).json()["sections"]

    assert [(s["phase"], s["key"]) for s in listed] == [
        ("planning", "acceptance"),
        ("planning", "engagement_letter"),
        ("planning", "understanding"),
        ("planning", "materiality"),
        ("planning", "risk_response"),
        ("completion", "subsequent_receipts"),
        ("completion", "representation"),
    ]
    assert all(s["current"] is None and s["history"] == [] for s in listed)
    pending = paper(client, engagement)["content"]["open_items"]
    assert "Engagement acceptance is not marked done" in pending
    assert "Management representation is not marked done" in pending


def test_a_part_filled_section_saves_in_progress_but_not_done(client: TestClient) -> None:  # noqa: F811
    engagement = engagement_with_bills(client)

    part = save(client, engagement, "acceptance", {"client_status": "new"}, "in_progress")
    refused = save(client, engagement, "acceptance", {"client_status": "new"}, "done")

    assert part.status_code == 201, part.text
    assert refused.status_code == 400
    assert refused.json()["detail"].startswith("Nothing was saved. To mark this section done")
    assert "Decision" in refused.json()["detail"]
    shown = section(client, engagement, "acceptance")
    assert shown["current"]["status"] == "in_progress"
    assert shown["current"]["answers"] == {"client_status": "new"}


def test_every_version_is_kept_and_the_newest_is_current(
    client: TestClient,  # noqa: F811
    app_connection: Connection,
) -> None:
    engagement = engagement_with_bills(client)

    save(client, engagement, "acceptance", {"client_status": "new"}, "in_progress")
    done = save(client, engagement, "acceptance", ACCEPTANCE)

    assert done.status_code == 201, done.text
    shown = section(client, engagement, "acceptance")
    assert [v["status"] for v in shown["history"]] == ["done", "in_progress"]
    assert shown["current"]["recorded_by"] == WHO
    rows = app_connection.execute(
        text("SELECT count(*) FROM audit_section_record WHERE engagement_id = :e"),
        {"e": engagement},
    ).scalar_one()
    assert rows == 2
    pending = paper(client, engagement)["content"]["open_items"]
    assert "Engagement acceptance is not marked done" not in pending


def test_details_are_needed_when_a_concern_is_raised(client: TestClient) -> None:  # noqa: F811
    engagement = engagement_with_bills(client)

    refused = save(client, engagement, "acceptance", {**ACCEPTANCE, "integrity_concern": "yes"})
    explained = save(
        client,
        engagement,
        "acceptance",
        {**ACCEPTANCE, "integrity_concern": "yes", "integrity_details": "Resolved. Made-up."},
    )

    assert refused.status_code == 400
    assert "Details of the concern" in refused.json()["detail"]
    assert explained.status_code == 201, explained.text


def test_a_decision_to_decline_is_shown_as_a_pending_matter(client: TestClient) -> None:  # noqa: F811
    engagement = engagement_with_bills(client)

    save(client, engagement, "acceptance", {**ACCEPTANCE, "decision": "decline"})

    pending = paper(client, engagement)["content"]["open_items"]
    assert "Engagement acceptance records a decision to decline" in pending


def test_wrong_answers_are_refused_in_plain_words(client: TestClient) -> None:  # noqa: F811
    engagement = engagement_with_bills(client)
    cases: list[tuple[str, dict[str, Any], str]] = [
        ("acceptance", {"independence": "maybe"}, "choose yes or no"),
        ("acceptance", {"decision": "perhaps"}, "choose one of the listed answers"),
        ("acceptance", {"decision_date": "01-04-2026"}, "YYYY-MM-DD"),
        ("acceptance", {"nonsense": "x"}, "no answer called nonsense"),
        ("materiality", {"overall": "1.005"}, "Materiality (₹)"),
        ("materiality", {"overall": "-5"}, "cannot be negative"),
        ("materiality", {"percentage": "150"}, "percentage"),
        ("subsequent_receipts", {"customers_tested": "ten"}, "whole number"),
        ("risk_response", {"existence": {"level": "huge", "response": ""}}, "low, medium or high"),
        ("engagement_letter", {"covers_report": "yes"}, "tick or untick"),
    ]
    for key, answers, words in cases:
        refused = save(client, engagement, key, answers, "in_progress")
        assert refused.status_code == 400, (key, answers)
        assert refused.json()["detail"].startswith("Nothing was saved."), refused.text
        assert words in refused.json()["detail"], (words, refused.json()["detail"])
    assert (
        client.post(
            url(engagement, "audit-sections/no-such"),
            json={"answers": {}, "status": "in_progress", "recorded_by": WHO},
        ).status_code
        == 404
    )
    assert save(client, engagement, "acceptance", {}, "in_progress").status_code == 201
    nameless = client.post(
        url(engagement, "audit-sections/acceptance"),
        json={"answers": {}, "status": "in_progress", "recorded_by": " "},
    )
    assert nameless.status_code == 422


def test_answers_that_cannot_all_be_true_are_refused(client: TestClient) -> None:  # noqa: F811
    engagement = engagement_with_bills(client)
    year_end = client.get(f"/api/engagements/{engagement}").json()["periods"][0]["reporting_date"]
    cases: list[tuple[str, dict[str, Any], str]] = [
        ("materiality", {"overall": "100", "performance": "200"}, "cannot be more than"),
        ("materiality", {"performance": "100", "trivial": "100"}, "clearly trivial"),
        ("materiality", {"overall": "0"}, "more than zero"),
        (
            "engagement_letter",
            {"date_sent": "2026-05-02", "date_accepted": "2026-05-01"},
            "before it was sent",
        ),
        ("subsequent_receipts", {"period_from": year_end}, "after the year-end"),
        ("representation", {"letter_date": year_end}, "after the year-end"),
    ]
    for key, answers, words in cases:
        refused = save(client, engagement, key, answers, "in_progress")
        assert refused.status_code == 400, (key, answers)
        assert words in refused.json()["detail"], refused.json()["detail"]


def test_materiality_and_risk_are_the_papers_own_records(client: TestClient) -> None:  # noqa: F811
    engagement = engagement_with_bills(client)
    typed_earlier = client.post(
        url(engagement, "paper/texts"),
        json={"kind": "materiality", "body": "90000", "saved_by": WHO},
    )
    assert typed_earlier.status_code == 201

    before = section(client, engagement, "materiality")
    saved = save(client, engagement, "materiality", MATERIALITY)
    content = paper(client, engagement)["content"]

    assert before["current"] is None
    assert before["starting_answers"] == {"overall": "90000"}
    assert saved.status_code == 201, saved.text
    assert content["materiality"]["body"] == "100000.00"
    assert content["performance_materiality"]["body"] == "75000.00"
    assert content["materiality"]["saved_by"] == WHO
    assert "No materiality is recorded" not in content["open_items"]

    risks = {
        key: {"level": "medium", "response": "Confirm balances and test receipts after year-end."}
        for key in ("existence", "completeness", "valuation", "cut_off", "rights", "presentation")
    }
    answers = {
        **risks,
        "fraud": "Presumed. Cut-off testing of sales near the year-end.",
        "controls_reliance": "no",
        "overall": "Medium risk for receivables. Made-up.",
    }
    assert save(client, engagement, "risk_response", answers).status_code == 201
    content = paper(client, engagement)["content"]
    assert content["risk_assessment"]["body"] == "Medium risk for receivables. Made-up."
    shown = section(client, engagement, "risk_response")
    assert shown["current"]["answers"]["existence"]["level"] == "medium"


def test_the_paper_prints_planning_and_completion(client: TestClient) -> None:  # noqa: F811
    engagement = engagement_with_bills(client)
    save(client, engagement, "acceptance", ACCEPTANCE)
    save(client, engagement, "representation", {"signed_by": "Made-up Director"}, "in_progress")

    content = paper(client, engagement)["content"]
    printed = " ".join(pdf_text(client.get(url(engagement, "paper/pdf")).content).split())

    assert content["sections"][2] == "Planning"
    assert content["sections"][9] == "Completion"
    assert len(content["sections"]) == 11
    acceptance = content["phases"]["planning"][0]
    assert (acceptance["status"], acceptance["recorded_by"]) == ("done", WHO)
    assert ["Decision", "Accept"] in acceptance["lines"]
    assert "3. Planning" in printed
    assert "10. Completion" in printed
    assert "Engagement acceptance (SA 220; SA 210; ICAI Code of Ethics)" in printed
    assert "Decision approved by (engagement partner): Partner Made-up" in printed
    assert "Date of decision: 01 Apr 2026" in printed
    assert "Signed by (name and designation): Made-up Director" in printed
    assert "Status: Not started." in printed


def test_a_locked_paper_refuses_section_changes(client: TestClient) -> None:  # noqa: F811
    from tests.test_signoff_lock import approved

    engagement = approved(client)

    refused = save(client, engagement, "acceptance", ACCEPTANCE)

    assert refused.status_code == 409
