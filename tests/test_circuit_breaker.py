import pytest

from app.exceptions import WarehouseError
from app.patterns.circuit_breaker import CircuitBreaker


@pytest.mark.parametrize("probe_failed", [True, False])
async def test_states_and_stale_results(probe_failed):
    now = [0.0]
    cb = CircuitBreaker(clock=lambda: now[0])
    old = await cb.acquire()
    for _ in range(3):
        await cb.finish(await cb.acquire(), True)
    assert cb.state == "OPEN"
    await cb.finish(old, False)
    assert cb.state == "OPEN"
    with pytest.raises(WarehouseError):
        await cb.acquire()
    now[0] = 10
    probe = await cb.acquire()
    assert probe.probe
    with pytest.raises(WarehouseError):
        await cb.acquire()
    await cb.finish(probe, probe_failed)
    assert cb.state == ("OPEN" if probe_failed else "CLOSED")


async def test_cancel_probe_and_business_reset():
    cb = CircuitBreaker(threshold=1, recovery=0.01)
    await cb.finish(await cb.acquire(), True)
    cb.opened_at -= 1
    await cb.cancel(await cb.acquire())
    assert cb.state == "OPEN"
    cb.opened_at -= 1
    await cb.finish(await cb.acquire(), False)
    assert cb.state == "CLOSED"
    assert cb.failures == 0
