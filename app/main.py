import logging
import time
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from uuid import uuid4

import httpx
from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.api.health import router as health_router
from app.api.parts import router as parts_router
from app.api.work_orders import router
from app.clients.warehouse_client import WarehouseClient
from app.config import Settings
from app.diagnostics import event, request_id
from app.services.availability_service import AvailabilityService


def create_app(
    settings: Settings | None = None, transport: httpx.AsyncBaseTransport | None = None
) -> FastAPI:
    config = settings or Settings()

    @asynccontextmanager
    async def lifespan(application: FastAPI) -> AsyncIterator[None]:
        async with httpx.AsyncClient(
            base_url=str(config.warehouse_base_url),
            transport=transport,
            timeout=config.warehouse_timeout_seconds,
            limits=httpx.Limits(
                max_connections=config.bulkhead_max_concurrent_requests,
                max_keepalive_connections=config.bulkhead_max_concurrent_requests,
            ),
        ) as http:
            application.state.warehouse = WarehouseClient(http)
            application.state.availability = AvailabilityService(
                application.state.warehouse, config
            )
            application.state.ready = True
            try:
                yield
            finally:
                application.state.ready = False

    application = FastAPI(title="Сервис заявок", lifespan=lifespan)
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s"
    )
    application.include_router(health_router)

    @application.middleware("http")
    async def identify_request(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        identifier = str(uuid4())
        token = request_id.set(identifier)
        started = time.monotonic()
        try:
            event("request_start", path=request.url.path)
            response = await call_next(request)
            response.headers["X-Request-ID"] = identifier
            return response
        finally:
            event("request_end", duration_seconds=time.monotonic() - started)
            request_id.reset(token)

    application.include_router(router)
    application.include_router(parts_router)

    @application.exception_handler(RequestValidationError)
    async def validation_error(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=400, content={"detail": "Некорректные входные параметры"}
        )

    return application


app = create_app()
