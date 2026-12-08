from fastapi.testclient import TestClient

from app.main import create_app


def test_work_orders():
    with TestClient(create_app()) as client:
        assert client.get("/api/v1/work-orders/42").json()["id"] == 42
        assert client.get("/api/v1/work-orders/999").status_code == 404
