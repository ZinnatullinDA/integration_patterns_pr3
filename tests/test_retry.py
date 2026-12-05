import pytest

from app.exceptions import WarehouseError
from app.patterns.retry import retry


@pytest.mark.parametrize("retryable,expected", [(True, 2), (False, 1)])
async def test_attempts(retryable, expected):
    calls = 0

    async def fail():
        nonlocal calls
        calls += 1
        raise WarehouseError("FAIL", 503, retryable)

    with pytest.raises(WarehouseError):
        await retry(fail, 2, 0, 0)
    assert calls == expected


async def test_recovery():
    calls = 0

    async def call():
        nonlocal calls
        calls += 1
        if calls == 1:
            raise WarehouseError("FAIL", 503, True)
        return False

    assert await retry(call, 2, 0, 0) is False
    assert calls == 2
