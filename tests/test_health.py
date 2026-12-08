from fastapi.testclient import TestClient

from app.main import create_app


def test_health_and_request_id():
    with TestClient(create_app()) as client:
        live = client.get("/health/live")
        assert live.status_code == 200
        assert client.get("/health/ready").status_code == 200
        response = client.get("/health/diagnostics")
        assert response.json()["bulkhead_active"] == 0
        assert response.headers["X-Request-ID"] != live.headers["X-Request-ID"]
