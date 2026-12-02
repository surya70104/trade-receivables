"""The history of book balances and settings (DEC-36)."""

from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient

from oak_receivables.services import history
from tests.test_api_paper import engagement_with_bills, url
from tests.test_api_upload import client  # noqa: F401  (client is a fixture)
from tests.test_pass_a1_reconciliation import balance


def read(client: TestClient, engagement: str) -> dict[str, Any]:  # noqa: F811
    response = client.get(url(engagement, "history"))
    assert response.status_code == 200, response.text
    result: dict[str, Any] = response.json()
    return result


def settings(client: TestClient, engagement: str, **values: Any) -> int:  # noqa: F811
    return client.put(
        url(engagement, "settings"), json={**values, "recorded_by": "Asha Made-up"}
    ).status_code


def test_a_new_engagement_has_no_history(client: TestClient) -> None:  # noqa: F811
    engagement = engagement_with_bills(client)

    assert read(client, engagement) == {"book_balances": [], "settings": []}


def test_every_book_balance_stays_listed_newest_first(client: TestClient) -> None:  # noqa: F811
    engagement = engagement_with_bills(client)

    for amount in ("100.00", "250.50", "100.00"):
        balance(client, engagement, amount)

    rows = read(client, engagement)["book_balances"]
    assert [r["amount"] for r in rows] == ["100.00", "250.50", "100.00"]
    assert all(r["period"] == "current" and r["recorded_at"] for r in rows)


def test_saving_the_same_balance_again_adds_nothing(client: TestClient) -> None:  # noqa: F811
    engagement = engagement_with_bills(client)

    balance(client, engagement, "100.00")
    balance(client, engagement, "100")

    assert len(read(client, engagement)["book_balances"]) == 1


def test_settings_changes_are_kept_including_back_to_the_standard(
    client: TestClient,  # noqa: F811
) -> None:
    engagement = engagement_with_bills(client)

    assert settings(client, engagement, book_tolerance="1.00") == 200
    assert settings(client, engagement, book_tolerance="1") == 200  # the same value
    assert settings(client, engagement, operational_day_limits=[45, 365]) == 200
    assert settings(client, engagement) == 200  # both back to the standard

    rows = read(client, engagement)["settings"]
    assert [(r["operational_day_limits"], r["book_tolerance"]) for r in rows] == [
        (None, None),
        ([45, 365], None),
        (None, "1.00"),
    ]


def test_choosing_the_standard_when_it_already_applies_adds_nothing(
    client: TestClient,  # noqa: F811
) -> None:
    engagement = engagement_with_bills(client)

    assert settings(client, engagement) == 200

    assert read(client, engagement)["settings"] == []


def test_a_full_history_refuses_the_change_and_keeps_the_saved_value(
    client: TestClient,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(history, "MAX_VALUE_CHANGES", 1)
    engagement = engagement_with_bills(client)
    balance(client, engagement, "100.00")

    refused = client.put(
        url(engagement, "periods/current/book-balance"),
        json={"amount": "200.00", "recorded_by": "Asha Made-up"},
    )

    assert refused.status_code == 409 and "recorded changes" in refused.json()["detail"]
    assert client.get(url(engagement, "")[:-1]).json()["periods"][0]["book_balance"] == "100.00"
    assert len(read(client, engagement)["book_balances"]) == 1


def test_an_unknown_engagement_has_no_history_to_show(client: TestClient) -> None:  # noqa: F811
    response = client.get(url("00000000-0000-0000-0000-000000000000", "history"))

    assert response.status_code == 404
