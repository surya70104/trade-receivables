"""Customer summary against the test database, as the limited app role. Rolled back after
each test."""

from __future__ import annotations

import uuid
from decimal import Decimal
from typing import Any

from fastapi.testclient import TestClient

from tests.excel import bill, workbook
from tests.test_api_upload import client, make, send  # noqa: F401  (client is a fixture)


def customers(*codes: str) -> list[dict[str, Any]]:
    return [{"Customer code": code, "Customer name": f"Name {code}"} for code in codes]


def loaded(
    client: TestClient,  # noqa: F811
    bills: list[dict[str, Any]],
    known: tuple[str, ...],
    **engagement: Any,
) -> str:
    engagement_id: str = make(client, **engagement)["id"]
    response = send(client, engagement_id, workbook(bills, customers(*known)))
    assert response.status_code == 201, response.text
    return engagement_id


def summary(client: TestClient, engagement: str, query: str = "") -> dict[str, Any]:  # noqa: F811
    response = client.get(f"/api/engagements/{engagement}/party-summary{query}")
    assert response.status_code == 200, response.text
    result: dict[str, Any] = response.json()
    return result


def figures(row: dict[str, Any] | None) -> tuple[Any, ...]:
    assert row is not None
    return (row["bills"], row["positive"], row["credit"], row["net"], row["share_percent"])


EXAMPLE = [
    bill(Customer_code="A", Amount=900),
    bill(Customer_code="A", Amount=-100),
    bill(Customer_code="B", Amount=400),
    bill(Customer_code="C", Amount=-200),
]


def test_the_example_from_the_plan(client: TestClient) -> None:  # noqa: F811
    result = summary(client, loaded(client, EXAMPLE, ("A", "B", "C")))

    assert [c["party_code"] for c in result["customers"]] == ["A", "B", "C"]
    assert [figures(c["current"]) for c in result["customers"]] == [
        (2, "900.00", "-100.00", "800.00", "66.67"),
        (1, "400.00", "0.00", "400.00", "33.33"),
        (1, "0.00", "-200.00", "-200.00", None),
    ]
    totals = result["years"][0]["totals"]
    assert totals == {
        "bills": 4,
        "positive": "1300.00",
        "credit": "-300.00",
        "net": "1000.00",
        "positive_net_total": "1200.00",
    }
    assert result["share_rule_status"].startswith("provisional")


def test_both_years_stay_apart_and_missing_years_show_zero(client: TestClient) -> None:  # noqa: F811
    engagement = loaded(
        client,
        [
            bill(Customer_code="A", Amount=100),
            bill(Customer_code="A", Amount=70, Period="prior"),
            bill(Customer_code="B", Amount=30, Period="prior"),
        ],
        ("A", "B", "NOBILLS"),
    )

    result = summary(client, engagement)

    rows = {c["party_code"]: c for c in result["customers"]}
    assert set(rows) == {"A", "B"}
    assert figures(rows["A"]["current"]) == (1, "100.00", "0.00", "100.00", "100.00")
    assert figures(rows["A"]["prior"]) == (1, "70.00", "0.00", "70.00", "70.00")
    assert figures(rows["B"]["current"]) == (0, "0.00", "0.00", "0.00", None)
    assert figures(rows["B"]["prior"]) == (1, "30.00", "0.00", "30.00", "30.00")
    assert [(y["kind"], y["totals"]["net"]) for y in result["years"]] == [
        ("current", "100.00"),
        ("prior", "100.00"),
    ]


def test_without_a_prior_year_nothing_is_shown_for_it(client: TestClient) -> None:  # noqa: F811
    engagement = loaded(client, [bill()], ("C001",), prior_reporting_date=None)

    result = summary(client, engagement)

    assert [y["kind"] for y in result["years"]] == ["current"]
    assert result["customers"][0]["prior"] is None


def test_unknown_customers_and_undated_bills_are_included(client: TestClient) -> None:  # noqa: F811
    engagement = loaded(
        client,
        [
            bill(Customer_code="C001", Amount=0.1, Bill_date=None),
            bill(Customer_code="C001", Amount=0.2),
            bill(Customer_code="ghost", Amount=5),
            bill(Customer_code="GHOST", Amount=7),
        ],
        ("C001",),
    )

    result = summary(client, engagement)

    rows = {c["party_code"]: c for c in result["customers"]}
    assert (rows["C001"]["party_name"], rows["C001"]["in_customer_list"]) == ("Name C001", True)
    assert rows["C001"]["current"]["net"] == "0.30"
    for code in ("ghost", "GHOST"):
        assert (rows[code]["party_name"], rows[code]["in_customer_list"]) == (None, False)
    assert result["years"][0]["totals"]["net"] == "12.30"


def test_equal_totals_are_ordered_by_code(client: TestClient) -> None:  # noqa: F811
    bills = [bill(Customer_code=c, Amount=10) for c in ("B", "C", "A")]

    result = summary(client, loaded(client, bills, ("A", "B", "C")))

    assert [c["party_code"] for c in result["customers"]] == ["A", "B", "C"]


def test_no_positive_totals_means_no_shares(client: TestClient) -> None:  # noqa: F811
    bills = [bill(Customer_code="A", Amount=-1), bill(Customer_code="B", Amount=0)]

    result = summary(client, loaded(client, bills, ("A", "B")))

    assert [c["current"]["share_percent"] for c in result["customers"]] == [None, None]
    assert result["years"][0]["totals"]["positive_net_total"] == "0.00"


def test_pages_keep_whole_year_totals_and_shares(client: TestClient) -> None:  # noqa: F811
    engagement = loaded(client, EXAMPLE, ("A", "B", "C"))
    whole = summary(client, engagement)

    pages = [summary(client, engagement, f"?limit=1&offset={n}") for n in range(4)]

    assert [c for p in pages for c in p["customers"]] == whole["customers"]
    assert all(p["years"] == whole["years"] for p in pages)
    assert all(p["total_customers"] == 3 for p in pages)
    assert pages[3]["customers"] == []


def test_the_bills_behind_each_total_add_up_to_it(client: TestClient) -> None:  # noqa: F811
    bills = [
        bill(Customer_code=code, Amount=amount, Period=period)
        for code, amount, period in [
            ("A", "9999999999999999.99", "current"),
            ("A", "9999999999999999.99", "current"),
            ("A", -0.01, "current"),
            ("X Y&Z#1", 12.34, "current"),
            ("A", 5, "prior"),
        ]
    ]
    engagement = loaded(client, bills, ("A",))
    result = summary(client, engagement)

    everything = Decimal(0)
    for row in result["customers"]:
        for kind in ("current", "prior"):
            page = client.get(
                f"/api/engagements/{engagement}/bills",
                params={"period": kind, "party_code": row["party_code"], "limit": 500},
            ).json()
            assert page["total"] == len(page["bills"]) == row[kind]["bills"]
            assert {b["party_code"] for b in page["bills"]} <= {row["party_code"]}
            added = sum((Decimal(b["amount"]) for b in page["bills"]), Decimal(0))
            assert added == Decimal(row[kind]["net"])
            everything += added
    assert everything == sum((Decimal(y["totals"]["net"]) for y in result["years"]), Decimal(0))
    assert result["years"][0]["totals"]["positive"] == "20000000000000012.32"


def test_one_engagement_never_sees_anothers_data(client: TestClient) -> None:  # noqa: F811
    first = loaded(client, [bill(Customer_code="C001", Amount=1)], ("C001",))
    loaded(client, [bill(Customer_code="C001", Amount=1000)], ("C001",))

    result = summary(client, first)
    bills = client.get(f"/api/engagements/{first}/bills", params={"party_code": "C001"}).json()

    assert result["years"][0]["totals"]["net"] == "1.00"
    assert [b["amount"] for b in bills["bills"]] == ["1.00"]


def test_filter_is_exact_and_safe(client: TestClient) -> None:  # noqa: F811
    engagement = loaded(client, [bill(Customer_code="C001")], ("C001",))
    url = f"/api/engagements/{engagement}/bills"

    for code in ("c001", "C00", "C001' OR '1'='1", "%"):
        assert client.get(url, params={"party_code": code}).json()["total"] == 0
    for code in ("", "a\x00b", "x" * 201):
        assert client.get(url, params={"party_code": code}).status_code == 422


def test_before_any_upload_and_unknown_engagement(client: TestClient) -> None:  # noqa: F811
    result = summary(client, make(client)["id"])

    assert (result["total_customers"], result["customers"]) == (0, [])
    assert [y["totals"]["net"] for y in result["years"]] == ["0.00", "0.00"]
    missing = client.get(f"/api/engagements/{uuid.uuid4()}/party-summary")
    assert missing.status_code == 404
