from __future__ import annotations

from fastapi.testclient import TestClient

from oak_receivables.config import Settings
from oak_receivables.main import create_app

# Port 1: nothing listens there.
NOBODY = "postgresql+psycopg://oak_receivables_app:not-a-real-password@127.0.0.1:1/oak_receivables"


def test_health_without_a_database() -> None:
    response = TestClient(create_app(Settings())).get("/api/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "module": "trade-receivables",
        "version": "0.1.0",
        "database": "not_configured",
    }


def test_health_reports_an_unreachable_database_without_leaking_details() -> None:
    response = TestClient(create_app(Settings(database_url=NOBODY))).get("/api/health")

    assert response.status_code == 200
    assert response.json()["database"] == "unreachable"
    assert "not-a-real-password" not in response.text
    assert "127.0.0.1" not in response.text


def test_health_reports_a_reachable_database(test_database: tuple[str, str]) -> None:
    # The test database stands in for the real one; the health check only reads "SELECT 1".
    settings = Settings(database_url=test_database[1])

    response = TestClient(create_app(settings)).get("/api/health")

    assert response.json()["database"] == "connected"


def test_every_response_has_the_security_headers() -> None:
    client = TestClient(create_app(Settings()))

    for path in ("/api/health", "/api/does-not-exist"):
        headers = client.get(path).headers
        assert headers["cache-control"] == "no-store"
        assert headers["x-content-type-options"] == "nosniff"
        assert headers["referrer-policy"] == "no-referrer"
