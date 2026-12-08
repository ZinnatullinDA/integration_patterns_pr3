from urllib.parse import quote

import httpx
from pydantic import BaseModel, ConfigDict, ValidationError

from app.diagnostics import event
from app.exceptions import WarehouseError


class WarehouseResponse(BaseModel):
    model_config = ConfigDict(strict=True)
    sku: str
    quantity: int
    available: bool


class WarehouseClient:
    def __init__(self, http: httpx.AsyncClient) -> None:
        self.http = http

    async def availability(self, sku: str, quantity: int) -> bool:
        event("warehouse_request", sku=sku, quantity=quantity)
        try:
            response = await self.http.get(
                f"/v1/parts/{quote(sku, safe='')}/availability",
                params={"quantity": quantity},
            )
        except httpx.TimeoutException as exc:
            raise WarehouseError("WAREHOUSE_TIMEOUT", 504, True) from exc
        except httpx.TransportError as exc:
            raise WarehouseError("WAREHOUSE_UNAVAILABLE", 503, True) from exc
        if response.status_code in (400, 404):
            raise WarehouseError(
                "INVALID_REQUEST" if response.status_code == 400 else "UNKNOWN_SKU",
                response.status_code,
                technical=False,
            )
        if response.status_code != 200:
            raise WarehouseError(
                "WAREHOUSE_UNAVAILABLE", 503, response.status_code in (502, 503, 504)
            )
        try:
            result = WarehouseResponse.model_validate(response.json())
            if result.sku != sku or result.quantity != quantity:
                raise ValueError("Response does not match request")
        except (ValueError, ValidationError) as exc:
            raise WarehouseError("INVALID_WAREHOUSE_RESPONSE", 502) from exc
        event("warehouse_success", available=result.available)
        return result.available
