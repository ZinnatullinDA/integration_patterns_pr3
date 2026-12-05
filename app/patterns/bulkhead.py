from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from app.diagnostics import event
from app.exceptions import WarehouseError


class Bulkhead:
    """Event-loop-local counter: admission has no await and cannot interleave."""

    def __init__(self, limit: int = 3) -> None:
        self.limit = limit
        self.active = 0

    @asynccontextmanager
    async def slot(self) -> AsyncIterator[None]:
        if self.active >= self.limit:
            event("bulkhead_rejected", active=self.active)
            raise WarehouseError("BULKHEAD_FULL", 503, technical=False)
        self.active += 1
        event("bulkhead_acquired", active=self.active)
        try:
            yield
        finally:
            self.active -= 1
            event("bulkhead_released", active=self.active)
