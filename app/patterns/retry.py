import asyncio
import random
from collections.abc import Awaitable, Callable
from typing import TypeVar
from app.exceptions import WarehouseError

T = TypeVar("T")


async def retry(call: Callable[[], Awaitable[T]], attempts: int,
                delay: float, jitter: float,
                before_attempt: Callable[[], Awaitable[None]] | None = None) -> T:
    for attempt in range(attempts):
        if before_attempt is not None:
            await before_attempt()
        try:
            return await call()
        except WarehouseError as exc:
            if not exc.retryable or attempt + 1 == attempts:
                raise
            await asyncio.sleep(delay + random.uniform(0, jitter))
    raise AssertionError("At least one attempt required")
