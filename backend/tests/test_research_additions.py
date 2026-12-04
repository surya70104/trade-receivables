"""DEC-40: shared bill data, the bill-date comparison, the standard on each card, and the
conclusion stated early."""

from __future__ import annotations

import json
import uuid
from datetime import date
from decimal import Decimal
from typing import Any

import pytest
from fastapi.testclient import TestClient

from oak_receivables.services import ai_draft, shared_data, statutory
from tests.test_api_paper import add_card, engagement_with_bills, paper, pdf_text, url, write
from tests.test_api_upload import client  # noqa: F401  (client is a fixture)

YEAR_END = date(2026, 3, 31)


def words(client: TestClient, engagement: str) -> str:  # noqa: F811
    return " ".join(pdf_text(client.get(url(engagement, "paper/pdf")).content).split())


def shared(client: TestClient, engagement: str) -> dict[str, Any]:  # noqa: F811
    response = client.get(url(engagement, "shared-bill-data"))
    assert response.status_code == 200, response.text
    assert response.headers["content-disposition"] == 'attachment; filename="shared-bill-data.json"'
    result: dict[str, Any] = json.loads(response.content)
    return result


# ---- shared bill data -------------------------------------------------------


def test_the_shared_data_has_every_bill_and_the_papers_own_totals(
    client: TestClient,  # noqa: F811
) -> None:
    engagement = engagement_with_bills(client)
    content = paper(client, engagement)["content"]

    data = shared(client, engagement)

    for year in data["years"]:
        kind = year["year"]
        assert year["bills"] == content["register"][kind]
        total = sum((Decimal(b["amount"]) for b in year["bills"]), Decimal("0"))
        assert total == Decimal(year["totals"]["net"])
        statutory_year = next(
            y for y in content["ageing"]["statutory"]["years"] if y["kind"] == kind
        )
        assert year["schedule_iii_columns"] == {
            t["key"]: t["column_totals"] for t in statutory_year["tables"]
        }
    assert data["fingerprint"] == shared_data.fingerprint(data["years"])


def test_the_fingerprint_is_steady_and_shows_any_changed_figure(
    client: TestClient,  # noqa: F811
) -> None:
    engagement = engagement_with_bills(client)
    first = shared(client, engagement)

    assert shared(client, engagement)["fingerprint"] == first["fingerprint"]
    first["years"][0]["bills"][0]["amount"] = "0.01"
    assert shared_data.fingerprint(first["years"]) != first["fingerprint"]


def test_an_unknown_engagement_has_no_shared_data(client: TestClient) -> None:  # noqa: F811
    response = client.get(url(str(uuid.uuid4()), "shared-bill-data"))

    assert response.status_code == 404


# ---- the bill-date comparison -----------------------------------------------


@pytest.mark.parametrize(
    ("unbilled", "billed", "column"),
    [
        (False, date(2025, 10, 1), "under_6_months"),
        (False, date(2025, 9, 30), "months_6_to_1_year"),
        (False, date(2025, 3, 31), "years_1_to_2"),
        (False, date(2024, 3, 31), "years_2_to_3"),
        (False, date(2023, 3, 31), "years_2_to_3"),
        (False, date(2023, 3, 30), "over_3_years"),
        (None, date(2025, 3, 31), "years_1_to_2"),
        (True, date(2025, 3, 31), "unbilled"),
        (False, None, "undated"),
        (False, date(2026, 4, 1), "undated"),
    ],
)
def test_counting_from_the_bill_date_uses_the_same_limits(
    unbilled: bool | None, billed: date | None, column: str
) -> None:
    assert statutory.bill_date_column(unbilled, billed, YEAR_END) == column


def test_both_ways_of_counting_cover_the_same_money(client: TestClient) -> None:  # noqa: F811
    engagement = engagement_with_bills(client)

    years = client.get(url(engagement, "statutory-ageing")).json()["years"]

    for year in years:
        rows = year["bill_date_comparison"]
        for basis in ("for_disclosure", "from_bill_date"):
            total = sum((Decimal(r[basis]["amount"]) for r in rows), Decimal("0"))
            assert total == Decimal(year["total_in_tables"]["amount"])
            assert sum(r[basis]["bills"] for r in rows) == year["total_in_tables"]["bills"]
        for row in rows:
            in_tables = sum(
                (Decimal(t["column_totals"][row["key"]]["amount"]) for t in year["tables"]),
                Decimal("0"),
            )
            assert Decimal(row["for_disclosure"]["amount"]) == in_tables
    assert "not for disclosure" in words(client, engagement)


# ---- the standard on each test, and the conclusion early --------------------


def test_a_recorded_test_must_name_its_standard(client: TestClient) -> None:  # noqa: F811
    engagement = engagement_with_bills(client)

    assert add_card(client, engagement, standard="  ").status_code == 422
    saved = add_card(client, engagement, standard=" SA 505 ")

    assert saved.status_code == 201, saved.text
    assert saved.json()["current"]["standard"] == "SA 505"
    assert "Standard followed: SA 505" in words(client, engagement)
    assert "SA 505" not in str(ai_draft.figures(paper(client, engagement)["content"]).values())


def test_the_modules_own_tests_claim_a_standard_only_where_one_is_followed(
    client: TestClient,  # noqa: F811
) -> None:
    engagement = engagement_with_bills(client)

    cards = {
        c["title"]: c["standard"]
        for c in paper(client, engagement)["content"]["automatic_procedures"]
    }

    assert cards["Confirmation tracking (SA 505)"].startswith("SA 505")
    assert "not a Standard on Auditing" in cards["Schedule III Division II ageing"]
    for title in ("Total checks (tie-out)", "Exception checks", "Customer-wise summary"):
        assert cards[title] == "No Standard on Auditing is claimed for this module test."


def test_the_conclusion_is_also_stated_early(client: TestClient) -> None:  # noqa: F811
    engagement = engagement_with_bills(client)
    heading = "Conclusion, stated early (also in section 11)"
    assert f"{heading} No conclusion has been saved." in words(client, engagement)

    write(client, engagement, "Made-up early conclusion")

    printed = words(client, engagement)
    assert f"{heading} Made-up early conclusion" in printed
    assert printed.index(heading) < printed.index("2. Objective")
