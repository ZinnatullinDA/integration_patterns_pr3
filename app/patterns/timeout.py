import asyncio
from collections.abc import Awaitable, Callable
from typing import TypeVar
from app.exceptions import WarehouseError

T = TypeVar("T")


async def with_timeout(call: Callable[[], Awaitable[T]], seconds: float) -> T:
    try:
        async with asyncio.timeout(seconds):
            return await call()
    except TimeoutError as exc:
        raise WarehouseError("WAREHOUSE_TIMEOUT", 504, True) from exc
