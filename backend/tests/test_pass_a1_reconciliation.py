"""Stage A1: a zero standard allowed difference, and reasons for differences (DEC-31)."""

from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Connection, text
from sqlalchemy.exc import ProgrammingError

from tests.test_api_operational import get
from tests.test_api_paper import pdf_text, url
from tests.test_api_statutory import customer, full, loaded
from tests.test_api_upload import client  # noqa: F401  (client is a fixture)


def engagement_with(client: TestClient, book: str | None = "100.00") -> str:  # noqa: F811
    engagement = loaded(client, [full(Amount=99.99)], [customer("C001")])
    if book is not None:
        balance(client, engagement, book)
    return engagement


def balance(client: TestClient, engagement: str, amount: str) -> None:  # noqa: F811
    response = client.put(
        url(engagement, "periods/current/book-balance"),
        json={"amount": amount, "recorded_by": "Asha Made-up"},
    )
    assert response.status_code == 200, response.text


def year(client: TestClient, engagement: str) -> Any:  # noqa: F811
    return get(client, engagement, "checks")["years"][0]


def c3(client: TestClient, engagement: str) -> Any:  # noqa: F811
    return next(c for c in year(client, engagement)["checks"] if c["code"] == "C3")


def explain(client: TestClient, engagement: str, **changes: Any) -> Any:  # noqa: F811
    body = {
        "book_amount": "100.00",
        "positive_bills": "99.99",
        "reason": "Made-up timing difference",
        "recorded_by": "Asha",
        **changes,
    }
    return client.post(url(engagement, "periods/current/reconciliation-reasons"), json=body)


def test_one_paisa_now_fails_under_the_standard(client: TestClient) -> None:  # noqa: F811
    engagement = engagement_with(client)

    settings = get(client, engagement, "settings")

    assert (settings["book_tolerance"], settings["book_tolerance_is_standard"]) == ("0.00", True)
    assert (c3(client, engagement)["result"], c3(client, engagement)["difference"]) == (
        "failed",
        "-0.01",
    )


def test_an_engagements_own_difference_is_kept(client: TestClient) -> None:  # noqa: F811
    engagement = engagement_with(client)
    client.put(
        url(engagement, "settings"), json={"book_tolerance": "1.00", "recorded_by": "Asha Made-up"}
    )

    settings = get(client, engagement, "settings")

    assert (settings["book_tolerance"], settings["book_tolerance_is_standard"]) == ("1.00", False)
    assert c3(client, engagement)["result"] == "passed"


def test_saving_only_day_ranges_keeps_the_standard_unsaved(client: TestClient) -> None:  # noqa: F811
    engagement = engagement_with(client)

    saved = client.put(
        url(engagement, "settings"),
        json={"operational_day_limits": [45, 365], "recorded_by": "Asha Made-up"},
    ).json()

    assert saved["book_tolerance_is_standard"] is True


def test_a_reason_explains_but_does_not_pass_the_check(client: TestClient) -> None:  # noqa: F811
    engagement = engagement_with(client)

    response = explain(client, engagement, reason="  Made-up timing difference  ")

    assert response.status_code == 201, response.text
    comparison = year(client, engagement)["book_comparison"]
    assert comparison["explained"] is True
    assert c3(client, engagement)["result"] == "failed"
    [reason] = comparison["reasons"]
    assert (reason["reason"], reason["difference"], reason["applies"]) == (
        "Made-up timing difference",
        "-0.01",
        True,
    )
    printed = pdf_text(client.get(url(engagement, "paper/pdf")).content)
    assert "Made-up timing difference" in printed


def test_a_reason_stops_applying_when_an_amount_changes(client: TestClient) -> None:  # noqa: F811
    engagement = engagement_with(client)
    explain(client, engagement)

    balance(client, engagement, "101.00")

    comparison = year(client, engagement)["book_comparison"]
    assert comparison["explained"] is False
    assert [r["applies"] for r in comparison["reasons"]] == [False]
    printed = pdf_text(client.get(url(engagement, "paper/pdf")).content)
    assert "Made-up timing difference" not in printed


def test_the_newest_matching_reason_applies_and_history_stays(
    client: TestClient,  # noqa: F811
) -> None:
    engagement = engagement_with(client)
    explain(client, engagement, reason="first")
    explain(client, engagement, reason="second")

    reasons = year(client, engagement)["book_comparison"]["reasons"]

    assert [(r["reason"], r["applies"]) for r in reasons] == [("second", True), ("first", False)]


@pytest.mark.parametrize(
    ("changes", "status"),
    [
        ({"book_amount": "100.01"}, 409),
        ({"positive_bills": "100.00"}, 409),
        ({"reason": "  "}, 422),
        ({"reason": "x" * 2001}, 422),
        ({"reason": "a\x00b"}, 422),
        ({"recorded_by": ""}, 422),
        ({"book_amount": 100}, 422),
        ({"extra": 1}, 422),
    ],
)
def test_wrong_or_stale_reasons_are_refused(
    client: TestClient,  # noqa: F811
    changes: dict[str, Any],
    status: int,
) -> None:
    engagement = engagement_with(client)

    assert explain(client, engagement, **changes).status_code == status
    assert year(client, engagement)["book_comparison"]["reasons"] == []


def test_there_must_be_a_book_balance_and_a_difference(client: TestClient) -> None:  # noqa: F811
    without = engagement_with(client, None)
    agreeing = engagement_with(client, "99.99")

    assert explain(client, without).status_code == 409
    response = explain(client, agreeing, book_amount="99.99")
    assert response.status_code == 409
    assert "no difference" in response.json()["detail"]


@pytest.mark.parametrize(
    "statement",
    ["UPDATE reconciliation_reason SET reason = 'x'", "DELETE FROM reconciliation_reason"],
)
def test_the_app_account_cannot_rewrite_reasons(app_connection: Connection, statement: str) -> None:
    with pytest.raises(ProgrammingError) as caught:
        app_connection.execute(text(statement))

    assert getattr(caught.value.orig, "sqlstate", None) == "42501"
