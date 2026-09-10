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


def test_on_result_stores_result():
    from fastapi_server.src.main import RESULTS, on_result

    RESULTS.clear()

    message = {
        "request_id": "test-job-123",
        "grid": "11SLT8531568940",
        "status": "DONE",
        "summary": "Test summary",
        "sections": {
            "weather": {"data": {"temperature_2m": 80}}
        },
        "timestamp": "2026-09-10T00:00:00Z",
    }

    on_result(message)

    assert "test-job-123" in RESULTS

    result = RESULTS["test-job-123"]
    assert result["job_id"] == "test-job-123"
    assert result["grid"] == "11SLT8531568940"
    assert result["status"] == "DONE"
    assert result["summary"] == "Test summary"
    assert result["sections"]["weather"]["data"]["temperature_2m"] == 80


def test_on_result_normalizes_grid():
    from fastapi_server.src.main import RESULTS, on_result

    RESULTS.clear()

    message = {
        "request_id": "test-job-456",
        "grid": " 11slt 85315 68940 ",
        "summary": "Normalized grid test",
    }

    on_result(message)

    assert RESULTS["test-job-456"]["grid"] == "11SLT8531568940"


def test_on_sidebar_stores_weather():
    from fastapi_server.src.main import GRID_SECTIONS, on_sidebar

    GRID_SECTIONS.clear()

    message = {
        "grid": "11SLT8531568940",
        "temperature_2m": 78.5,
        "apparent_temperature": 81.0,
        "visibility": 120000,
        "wind_speed_10m": 8.5,
        "wind_gusts_10m": 12.0,
        "timestamp": "2026-09-10T00:00:00Z",
    }

    on_sidebar(message)

    assert "11SLT8531568940" in GRID_SECTIONS

    weather = GRID_SECTIONS["11SLT8531568940"]["sections"]["weather"]["data"]

    assert weather["temperature_2m"] == 78.5
    assert weather["apparent_temperature"] == 81.0
    assert weather["visibility"] == 120000
    assert weather["wind_speed_10m"] == 8.5
    assert weather["wind_gusts_10m"] == 12.0


def test_on_sidebar_ignores_empty_payload():
    from fastapi_server.src.main import GRID_SECTIONS, on_sidebar

    GRID_SECTIONS.clear()

    message = {
        "grid": "11SLT8531568940"
    }

    on_sidebar(message)

    assert GRID_SECTIONS == {}


def test_get_grid_sections_returns_cached_sections():
    from fastapi_server.src.main import GRID_SECTIONS

    GRID_SECTIONS.clear()

    GRID_SECTIONS["11SLT8531568940"] = {
        "grid": "11SLT8531568940",
        "sections": {
            "weather": {
                "data": {
                    "temperature_2m": 77.0
                }
            }
        },
        "updated_at": "2026-09-10T00:00:00Z",
    }

    response = client.get("/grid/11SLT8531568940/sections")

    assert response.status_code == 200

    data = response.json()

    assert "weather" in data
    assert data["weather"]["data"]["temperature_2m"] == 77.0


def test_get_grid_sections_normalizes_grid():
    from fastapi_server.src.main import GRID_SECTIONS

    GRID_SECTIONS.clear()

    GRID_SECTIONS["11SLT8531568940"] = {
        "grid": "11SLT8531568940",
        "sections": {
            "weather": {
                "data": {
                    "temperature_2m": 75.0
                }
            }
        },
        "updated_at": "2026-09-10T00:00:00Z",
    }

    response = client.get("/grid/11slt%2085315%2068940/sections")

    assert response.status_code == 200

    data = response.json()

    assert data["weather"]["data"]["temperature_2m"] == 75.0


def test_get_grid_sections_returns_empty_when_missing():
    from fastapi_server.src.main import GRID_SECTIONS

    GRID_SECTIONS.clear()

    response = client.get("/grid/99ZZZ9999999999/sections")

    assert response.status_code == 200
    assert response.json() == {}


def test_stream_result_returns_cached_result():
    from fastapi_server.src.main import RESULTS

    RESULTS.clear()

    RESULTS["job-123"] = {
        "job_id": "job-123",
        "grid": "11SLT8531568940",
        "status": "DONE",
        "summary": "Cached result",
        "sections": None,
        "updated_at": "2026-09-10T00:00:00Z",
    }

    response = client.get("/results/job-123/stream")

    assert response.status_code == 200
    assert "text/event-stream" in response.headers["content-type"]
    assert '"job_id": "job-123"' in response.text
    assert '"summary": "Cached result"' in response.text


def test_analyze_handles_publish_failure():
    from fastapi_server.src import main

    original_publish = main.publisher.publish

    try:
        main.publisher.publish.return_value = False

        response = client.post(
            "/analyze",
            json={
                "grid": "11SLT8531568940",
                "query": "What risks are near this location?"
            }
        )

        assert response.status_code != 200

    finally:
        main.publisher.publish = original_publish