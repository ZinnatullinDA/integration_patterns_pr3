import asyncio

from app.clients.warehouse_client import WarehouseClient
from app.config import Settings
from app.exceptions import WarehouseError
from app.patterns.bulkhead import Bulkhead
from app.patterns.circuit_breaker import CircuitBreaker
from app.patterns.retry import retry
from app.patterns.timeout import with_timeout


class AvailabilityService:
    def __init__(self, client: WarehouseClient, settings: Settings) -> None:
        self.client = client
        self.settings = settings
        self.bulkhead = Bulkhead(settings.bulkhead_max_concurrent_requests)
        self.breaker = CircuitBreaker(
            settings.circuit_breaker_failure_threshold,
            settings.circuit_breaker_recovery_seconds,
        )

    async def check(self, sku: str, quantity: int) -> bool:
        async with self.bulkhead.slot():
            return await self._guarded(sku, quantity)

    async def _guarded(self, sku: str, quantity: int) -> bool:
        permit = await self.breaker.acquire()
        try:
            result = await with_timeout(
                lambda: retry(
                    lambda: self._execute(sku, quantity),
                    1 if permit.probe else self.settings.retry_max_attempts,
                    self.settings.retry_delay_seconds,
                    self.settings.retry_jitter_seconds,
                    lambda: self.breaker.validate(permit),
                ),
                self.settings.request_deadline_seconds,
            )
        except WarehouseError as exc:
            if exc.reason != "CIRCUIT_OPEN":
                await self.breaker.finish(permit, exc.technical)
            raise
        except asyncio.CancelledError:
            await self.breaker.cancel(permit)
            raise
        else:
            await self.breaker.finish(permit, False)
            return result

    async def _execute(self, sku: str, quantity: int) -> bool:
        return await with_timeout(
            lambda: self.client.availability(sku, quantity),
            self.settings.warehouse_timeout_seconds
        )
