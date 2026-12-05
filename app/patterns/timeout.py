import asyncio
from collections.abc import Awaitable, Callable
from typing import TypeVar

from app.diagnostics import event
from app.exceptions import WarehouseError

T = TypeVar("T")


async def with_timeout(call: Callable[[], Awaitable[T]], seconds: float) -> T:
    try:
        async with asyncio.timeout(seconds):
            return await call()
    except TimeoutError as exc:
        event("timeout", reason="WAREHOUSE_TIMEOUT")
        raise WarehouseError("WAREHOUSE_TIMEOUT", 504, True) from exc
