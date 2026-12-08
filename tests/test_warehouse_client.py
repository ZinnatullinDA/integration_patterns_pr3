import httpx
import pytest

from app.clients.warehouse_client import WarehouseClient
from app.exceptions import WarehouseError


@pytest.mark.asyncio
@pytest.mark.parametrize("status", [200, 400, 404, 503, 502, 504, 500])
async def test_contract(status):
    def handler(request):
        assert request.url.path == "/v1/parts/P-42/availability"
        assert request.url.params["quantity"] == "3"
        return httpx.Response(
            status, json={"sku": "P-42", "quantity": 3, "available": False}
        )

    async with httpx.AsyncClient(
        base_url="http://warehouse", transport=httpx.MockTransport(handler)
    ) as http:
        client = WarehouseClient(http)
        if status == 200:
            assert await client.availability("P-42", 3) is False
        else:
            with pytest.raises(WarehouseError) as error:
                await client.availability("P-42", 3)
            assert error.value.technical == (status not in (400, 404))
