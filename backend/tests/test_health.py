from __future__ import annotations

from fastapi.testclient import TestClient

from oak_receivables.config import Settings
from oak_receivables.main import create_app

URL = "postgresql+psycopg://user:not-a-real-password@localhost:5432/oak_receivables"


def test_health_without_a_database() -> None:
    response = TestClient(create_app(Settings())).get("/api/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "module": "trade-receivables",
        "version": "0.1.0",
        "database_configured": False,
    }


def test_health_never_returns_the_database_url() -> None:
    response = TestClient(create_app(Settings(database_url=URL))).get("/api/health")

    assert response.json()["database_configured"] is True
    assert "not-a-real-password" not in response.text


def test_every_response_has_the_security_headers() -> None:
    client = TestClient(create_app(Settings()))

    for path in ("/api/health", "/api/does-not-exist"):
        headers = client.get(path).headers
        assert headers["cache-control"] == "no-store"
        assert headers["x-content-type-options"] == "nosniff"
        assert headers["referrer-policy"] == "no-referrer"
