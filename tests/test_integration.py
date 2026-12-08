import asyncio
import time
from contextlib import asynccontextmanager

import httpx
import pytest

from app.config import Settings
from app.main import create_app

URL = "/api/v1/parts/P-42/availability?quantity=3"


def stock(available=True):
    return httpx.Response(
        200, json={"sku": "P-42", "quantity": 3, "available": available}
    )


@asynccontextmanager
async def running(handler, **overrides):
    config = Settings(
        _env_file=None, retry_delay_seconds=0, retry_jitter_seconds=0, **overrides
    )
    app = create_app(config, httpx.MockTransport(handler))
    async with app.router.lifespan_context(app):
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            yield app.state.availability, client


async def test_bulkhead_keeps_work_order_available():
    entered = asyncio.Event()
    release = asyncio.Event()
    calls = 0

    async def slow(request):
        nonlocal calls
        calls += 1
        if calls == 3:
            entered.set()
        await release.wait()
        return stock()

    async with running(slow) as (service, client):
        tasks = [asyncio.create_task(client.get(URL)) for _ in range(3)]
        try:
            await asyncio.wait_for(entered.wait(), 1)
            assert service.bulkhead.active == 3
            started = time.monotonic()
            rejected = await client.get(URL)
            assert rejected.status_code == 503
            assert rejected.json()["reason"] == "BULKHEAD_FULL"
            order = await client.get("/api/v1/work-orders/42")
            elapsed = time.monotonic() - started
            assert order.status_code == 200
            assert elapsed < 0.3
            assert all(not task.done() for task in tasks)
            assert calls == 3
        finally:
            release.set()
            results = await asyncio.gather(*tasks)
        assert all(r.status_code == 200 for r in results)
        assert service.bulkhead.active == 0


@pytest.mark.parametrize("status", [400, 404, 200])
async def test_no_retry_for_business_response(status):
    calls = 0

    def handler(request):
        nonlocal calls
        calls += 1
        return stock(False) if status == 200 else httpx.Response(status)

    async with running(handler) as (service, client):
        service.breaker.failures = 2
        assert (await client.get(URL)).status_code == status
        assert calls == 1
        assert service.breaker.failures == 0


@pytest.mark.parametrize("first", [502, 503, 504, "network", "timeout"])
async def test_transient_failure_recovers(first):
    calls = 0

    def handler(request):
        nonlocal calls
        calls += 1
        if calls == 1:
            if first == "network":
                raise httpx.ConnectError("offline")
            if first == "timeout":
                raise httpx.ReadTimeout("slow")
            return httpx.Response(first)
        return stock()

    async with running(handler) as (service, client):
        assert (await client.get(URL)).status_code == 200
        assert calls == 2
        assert service.breaker.failures == 0


@pytest.mark.parametrize(
    "response",
    [
        httpx.Response(200, content=b"{broken"),
        httpx.Response(200, json={"sku": "P-42", "quantity": 3, "available": "false"}),
        httpx.Response(200, json={"sku": "other", "quantity": 3, "available": True}),
    ],
)
async def test_invalid_response_not_retried(response):
    calls = 0

    def handler(request):
        nonlocal calls
        calls += 1
        return response

    async with running(handler) as (service, client):
        result = await client.get(URL)
        assert result.status_code == 502
        assert result.json()["reason"] == "INVALID_WAREHOUSE_RESPONSE"
        assert result.json()["available"] is None
        assert calls == 1
        assert service.breaker.failures == 1
        assert service.bulkhead.active == 0


@pytest.mark.parametrize("probe_success", [True, False])
async def test_breaker_counts_operations_and_probe_has_no_retry(probe_success):
    calls = 0
    probing = False
    probe_entered = asyncio.Event()
    release = asyncio.Event()

    async def handler(request):
        nonlocal calls
        calls += 1
        if probing:
            probe_entered.set()
            await release.wait()
            return stock() if probe_success else httpx.Response(503)
        return httpx.Response(503)

    async with running(handler) as (service, client):
        for _ in range(3):
            assert (await client.get(URL)).status_code == 503
        assert calls == 6
        assert service.breaker.state == "OPEN"
        assert (await client.get(URL)).json()["reason"] == "CIRCUIT_OPEN"
        assert calls == 6
        assert (await client.get("/api/v1/work-orders/42")).status_code == 200
        assert (await client.get("/health/ready")).status_code == 200
        service.breaker.opened_at -= 11
        probing = True
        task = asyncio.create_task(client.get(URL))
        await asyncio.wait_for(probe_entered.wait(), 1)
        assert (await client.get(URL)).json()["reason"] == "CIRCUIT_OPEN"
        release.set()
        await task
        assert calls == 7
        assert service.breaker.state == ("CLOSED" if probe_success else "OPEN")
        assert service.bulkhead.active == 0


async def test_deadline_and_timeout_release_resources():
    cancelled = 0

    async def handler(request):
        nonlocal cancelled
        try:
            await asyncio.sleep(10)
        finally:
            cancelled += 1

    async with running(
        handler, warehouse_timeout_seconds=0.04, request_deadline_seconds=0.06
    ) as (service, client):
        started = time.monotonic()
        result = await client.get(URL)
        assert time.monotonic() - started < 0.3
        assert result.status_code == 504
        assert result.json()["available"] is None
        assert result.json()["reason"] == "WAREHOUSE_TIMEOUT"
        assert cancelled == 2
        assert service.breaker.failures == 1
        assert service.bulkhead.active == 0


async def test_cancelled_probe_releases_slot_and_permit():
    entered = asyncio.Event()

    async def handler(request):
        entered.set()
        await asyncio.Event().wait()

    async with running(handler) as (service, client):
        for _ in range(3):
            await service.breaker.finish(await service.breaker.acquire(), True)
        service.breaker.opened_at -= 11
        task = asyncio.create_task(service.check("P-42", 3))
        await entered.wait()
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        assert service.breaker.state == "OPEN"
        assert service.bulkhead.active == 0


async def test_other_operation_opens_breaker_before_retry():
    service_ref = []
    calls = 0

    async def handler(request):
        nonlocal calls
        calls += 1
        breaker = service_ref[0].breaker
        for _ in range(3):
            await breaker.finish(await breaker.acquire(), True)
        return httpx.Response(503)

    async with running(handler) as (service, client):
        service_ref.append(service)
        assert (await client.get(URL)).json()["reason"] == "CIRCUIT_OPEN"
        assert calls == 1
        assert service.breaker.state == "OPEN"
        assert service.bulkhead.active == 0
