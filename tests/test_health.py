from unittest.mock import patch

with patch("rmq_client.Rmq_Publisher"), \
     patch("rmq_client.Rmq_Receiver"):

    from fastapi_server.src.main import app

from fastapi.testclient import TestClient


def test_health():
    with TestClient(app) as client:
        response = client.get("/health")

        assert response.status_code == 200

        data = response.json()

        assert data["ok"] is True
        assert "results_cached" in data
        assert "grids_cached" in data