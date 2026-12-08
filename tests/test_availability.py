import httpx
import pytest
from fastapi.testclient import TestClient

from app.main import create_app


@pytest.mark.parametrize(
    "status,available,expected",
    [
        (200, True, 200),
        (200, False, 200),
        (400, None, 400),
        (404, None, 404),
        (503, None, 503),
    ],
)
def test_availability(status, available, expected):
    transport = httpx.MockTransport(
        lambda r: httpx.Response(
            status, json={"sku": "P-42", "quantity": 3, "available": available}
        )
    )
    with TestClient(create_app(transport=transport)) as client:
        response = client.get("/api/v1/parts/P-42/availability?quantity=3")
        assert response.status_code == expected
        assert response.json()["available"] is available
        if status != 200:
            assert response.json()["status"] == "UNKNOWN"


@pytest.mark.parametrize(
    "url",
    [
        "P-42/availability?quantity=0",
        "P-42/availability?quantity=no",
        "bad!/availability?quantity=3",
    ],
)
def test_validation(url):
    with TestClient(create_app()) as client:
        assert client.get("/api/v1/parts/" + url).status_code == 400
