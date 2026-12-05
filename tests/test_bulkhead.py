import asyncio

import pytest

from app.exceptions import WarehouseError
from app.patterns.bulkhead import Bulkhead


async def test_capacity_and_cancellation():
    bulkhead = Bulkhead(1)
    started = asyncio.Event()

    async def hold():
        async with bulkhead.slot():
            started.set()
            await asyncio.Event().wait()

    task = asyncio.create_task(hold())
    await started.wait()
    with pytest.raises(WarehouseError, match="BULKHEAD_FULL"):
        async with bulkhead.slot():
            pytest.fail("must reject")
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert bulkhead.active == 0
    with pytest.raises(ValueError):
        async with bulkhead.slot():
            raise ValueError()
    assert bulkhead.active == 0
