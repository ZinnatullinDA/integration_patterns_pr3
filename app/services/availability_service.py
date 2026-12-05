from app.clients.warehouse_client import WarehouseClient
from app.config import Settings
from app.patterns.retry import retry
from app.patterns.timeout import with_timeout


class AvailabilityService:
    def __init__(self, client: WarehouseClient, settings: Settings) -> None:
        self.client = client
        self.settings = settings

    async def check(self, sku: str, quantity: int) -> bool:
        return await with_timeout(
            lambda: retry(
                lambda: self._execute(sku, quantity),
                self.settings.retry_max_attempts,
                self.settings.retry_delay_seconds,
                self.settings.retry_jitter_seconds
            ),
            self.settings.request_deadline_seconds
        )

    async def _execute(self, sku: str, quantity: int) -> bool:
        return await with_timeout(
            lambda: self.client.availability(sku, quantity),
            self.settings.warehouse_timeout_seconds
        )
