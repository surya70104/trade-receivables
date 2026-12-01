from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from oak_receivables.config import Settings
from oak_receivables.main import create_app


@pytest.fixture
def client() -> TestClient:
    return TestClient(create_app(Settings()))


@pytest.mark.parametrize(
    "origin",
    [
        "https://example.com",
        "http://127.0.0.1.example.com",
        "null",
        # Another program's page on this computer.
        "http://localhost:3001",
        "http://127.0.0.1:5173",
        "http://localhost",
        "https://127.0.0.1:3020",
    ],
)
def test_changes_from_other_websites_are_refused(client: TestClient, origin: str) -> None:
    response = client.post("/api/engagements", json={}, headers={"Origin": origin})

    assert response.status_code == 403
    assert response.headers["cache-control"] == "no-store"


@pytest.mark.parametrize("origin", ["http://127.0.0.1:3020", "http://localhost:3020", None])
def test_local_changes_reach_the_app(client: TestClient, origin: str | None) -> None:
    headers = {"Origin": origin} if origin else {}

    # 503: the request got through, and there is no database in this test.
    response = client.post(
        "/api/engagements",
        json={"reference": "R", "client_name": "C", "current_reporting_date": "2026-03-31"},
        headers=headers,
    )

    assert response.status_code == 503
    assert response.json() == {"detail": "The database is not set up."}


@pytest.mark.parametrize("path", ["/docs", "/redoc"])
def test_pages_that_load_outside_scripts_are_off(client: TestClient, path: str) -> None:
    assert client.get(path).status_code == 404


@pytest.mark.parametrize("chunked", [False, True])
def test_an_oversized_request_is_refused_before_it_is_read(
    client: TestClient, chunked: bool
) -> None:
    big = b"x" * (7 * 1024 * 1024)
    # A generator is sent without saying its length.
    content = iter([big[: 4 * 1024 * 1024], big[4 * 1024 * 1024 :]]) if chunked else big

    response = client.post("/api/engagements", content=content)

    assert response.status_code == 413
    assert "too large" in response.json()["detail"]
    assert response.headers["cache-control"] == "no-store"


def test_other_host_names_are_refused(client: TestClient) -> None:
    assert client.get("/api/health", headers={"Host": "attacker.example"}).status_code == 400


def test_the_template_downloads_without_a_database(client: TestClient) -> None:
    response = client.get("/api/upload-template")

    assert response.status_code == 200
    assert response.content[:2] == b"PK"
    assert "trade-receivables-template.xlsx" in response.headers["content-disposition"]
