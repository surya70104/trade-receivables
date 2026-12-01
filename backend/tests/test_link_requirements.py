"""What the shared link asks of the paper, checked against the API and the exported PDF
(decision DEC-30)."""

from __future__ import annotations

from datetime import date
from typing import Any

from fastapi.testclient import TestClient

from oak_receivables.services import paper_pdf
from tests.test_api_paper import paper, pdf_text, sign, url, write
from tests.test_api_statutory import customer, full, loaded
from tests.test_api_upload import client  # noqa: F401  (client is a fixture)


def two_years(client: TestClient) -> str:  # noqa: F811
    undated = full(Amount=70, Bill_number="NODATE", **{"Bill date": None})
    undated["Ledger"] = "Export Debtors"
    return loaded(
        client,
        [
            full(Amount=500, Bill_number="NOW"),
            full(
                Amount=300, Bill_number="BEFORE", Period="prior", **{"Due date": date(2024, 5, 1)}
            ),
            undated,
        ],
        [customer("C001")],
    )


def printed(client: TestClient, engagement: str) -> str:  # noqa: F811
    return pdf_text(client.get(url(engagement, "paper/pdf")).content)


def section(words: str, start: str, end: str) -> str:
    return words[words.index(start) : words.index(end)]


def test_an_undated_bill_is_listed_with_its_ledger_and_customer(
    client: TestClient,  # noqa: F811
) -> None:
    words = printed(client, two_years(client))

    exceptions = " ".join(section(words, "7. Exceptions", "8. Underlying register").split())
    assert "Ledger" in exceptions
    assert "Export" in exceptions and "Debtors" in exceptions
    assert "C001 Name C001" in exceptions
    assert "E01" in exceptions


def test_the_customer_summary_sits_above_the_ageing_totals_for_both_years(
    client: TestClient,  # noqa: F811
) -> None:
    engagement = two_years(client)

    ageing = section(printed(client, engagement), "5. Ageing", "6. Confirmations")

    summary = ageing.index("Customer-wise summary, both years side by side")
    bands = ageing.index("Age from bill date (for follow-up")
    assert summary < bands
    heading = " ".join(ageing[bands : bands + 400].split())
    assert "Current year" in heading and "Previous year" in heading
    assert "Current trade receivables: both years side by side" in ageing
    content = paper(client, engagement)["content"]
    assert [c["party_code"] for c in content["ageing"]["customer_summary"]["customers"]] == ["C001"]


def test_every_test_the_module_runs_has_a_card(client: TestClient) -> None:  # noqa: F811
    engagement = two_years(client)

    content = paper(client, engagement)["content"]

    cards = content["automatic_procedures"]
    assert [c["title"] for c in cards] == [
        "Operational ageing from the bill date",
        "Schedule III Division II ageing",
        "Customer-wise summary",
        "Exception checks",
        "Total checks (tie-out)",
        "Confirmation tracking (SA 505)",
    ]
    assert all(c["performed"] and c["results"] for c in cards)
    assert cards[0]["results"] == ["Current year: 2 bills aged.", "Previous year: 1 bill aged."]
    flags = len(content["exceptions"]["items"])
    assert cards[3]["results"][0].startswith(f"{flags} flags raised; 0 with a response.")
    procedures = section(printed(client, engagement), "4. Procedure cards", "5. Ageing")
    for card in cards:
        assert card["title"] in procedures


def test_both_standards_are_cited_where_they_are_used(client: TestClient) -> None:  # noqa: F811
    words = printed(client, two_years(client))

    assert "SA 505" in section(words, "6. Confirmations", "7. Exceptions")
    assert "Schedule III" in section(words, "5. Ageing", "6. Confirmations")
    assert "(SA) 505" in section(words, "2. Objective", "3. Total checks")


def test_a_copy_signed_in_the_earlier_layout_still_prints(client: TestClient) -> None:  # noqa: F811
    engagement = two_years(client)
    write(client, engagement)
    assert sign(client, engagement).status_code == 201
    old: dict[str, Any] = paper(client, engagement)["content"]
    del old["automatic_procedures"], old["ageing"]["customer_summary"], old["ageing"]["citation"]

    data = paper_pdf.build_pdf(old, "a" * 64, [])

    assert data.startswith(b"%PDF-")
