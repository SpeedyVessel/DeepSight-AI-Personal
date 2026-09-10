from unittest.mock import patch

with patch("rmq_client.Rmq_Publisher"), \
     patch("rmq_client.Rmq_Receiver"):
    from fastapi_server.src.main import app, normalize_grid

from fastapi.testclient import TestClient

client = TestClient(app)


def test_health():
    response = client.get("/health")

    assert response.status_code == 200

    data = response.json()
    assert data["ok"] is True
    assert "results_cached" in data
    assert "grids_cached" in data


def test_normalize_grid():
    assert normalize_grid(" 32 TKT 9876 5432 ") == "32TKT98765432"
    assert normalize_grid("11slt 85315 68940") == "11SLT8531568940"
    assert normalize_grid("") == ""


def test_analyze_valid_request():
    response = client.post(
        "/analyze",
        json={
            "grid": "11SLT8531568940",
            "query": "What risks are near this location?"
        }
    )

    assert response.status_code == 200

    data = response.json()
    assert data["status"] == "QUEUED"
    assert "job_id" in data
    assert data["job_id"]


def test_analyze_query_too_short():
    response = client.post(
        "/analyze",
        json={
            "grid": "11SLT8531568940",
            "query": "Hi"
        }
    )

    assert response.status_code == 422


def test_analyze_missing_grid():
    response = client.post(
        "/analyze",
        json={
            "query": "What risks are near this location?"
        }
    )

    assert response.status_code == 422