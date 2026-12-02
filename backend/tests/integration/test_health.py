"""Startup, liveness and readiness tests."""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import app


def test_application_starts() -> None:
    with TestClient(app) as client:
        assert client.get("/health").status_code == 200


def test_liveness_matches_documented_contract(client: TestClient) -> None:
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "healthy",
        "service": "aether-journal-api",
        "version": "2.0.0",
    }


def test_readiness_reports_database_up(client: TestClient) -> None:
    response = client.get("/health/ready")

    assert response.status_code == 200
    assert response.json()["status"] == "ready"
    assert response.json()["database"] == "up"


def test_readiness_never_leaks_connection_details(client: TestClient) -> None:
    body = client.get("/health/ready").text.lower()

    for leaked in ("password", "postgresql", "sqlite", "host", "port"):
        assert leaked not in body


def test_service_banner(client: TestClient) -> None:
    response = client.get("/")

    assert response.status_code == 200
    assert response.json()["service"] == "aether-journal-api"


def test_legacy_db_probe_still_works(client: TestClient) -> None:
    response = client.get("/db-test")

    assert response.status_code == 200
    assert response.json() == {"database": "Connected successfully!", "test_result": 1}
