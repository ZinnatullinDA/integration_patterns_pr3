import asyncio

import pytest

from app.exceptions import WarehouseError
from app.patterns.timeout import with_timeout


async def test_timeout_cancels_operation():
    released = asyncio.Event()

    async def slow():
        try:
            await asyncio.sleep(10)
        finally:
            released.set()

    with pytest.raises(WarehouseError, match="WAREHOUSE_TIMEOUT"):
        await with_timeout(slow, 0.01)
    assert released.is_set()
