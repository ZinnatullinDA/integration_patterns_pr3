from app.clients.warehouse_client import WarehouseClient


class AvailabilityService:
    def __init__(self, client: WarehouseClient) -> None:
        self.client = client

    async def check(self, sku: str, quantity: int) -> bool:
        return await self.client.availability(sku, quantity)
