from contextlib import asynccontextmanager
from collections.abc import AsyncIterator
from app.exceptions import WarehouseError


class Bulkhead:
    def __init__(self, limit: int = 3) -> None:
        self.limit = limit
        self.active = 0

    @asynccontextmanager
    async def slot(self) -> AsyncIterator[None]:
        if self.active >= self.limit:
            raise WarehouseError("BULKHEAD_FULL", 503, technical=False)
        self.active += 1
        try:
            yield
        finally:
            self.active -= 1
