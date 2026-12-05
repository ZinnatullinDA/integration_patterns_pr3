from contextlib import asynccontextmanager
import httpx
from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from app.api.parts import router as parts_router
from app.services.availability_service import AvailabilityService
from app.config import Settings
from app.clients.warehouse_client import WarehouseClient
from app.api.work_orders import router


def create_app(settings: Settings | None = None,
               transport: httpx.AsyncBaseTransport | None = None) -> FastAPI:
    config = settings or Settings()

    @asynccontextmanager
    async def lifespan(application: FastAPI):
        async with httpx.AsyncClient(base_url=str(config.warehouse_base_url),
                                    transport=transport,
                                    timeout=config.warehouse_timeout_seconds,
                                    limits=httpx.Limits(
                                        max_connections=config.bulkhead_max_concurrent_requests,
                                        max_keepalive_connections=config.bulkhead_max_concurrent_requests)) as http:
            application.state.warehouse = WarehouseClient(http)
            application.state.availability = AvailabilityService(application.state.warehouse, config)
            yield

    application = FastAPI(title="Сервис заявок", lifespan=lifespan)
    application.include_router(router)
    application.include_router(parts_router)

    @application.exception_handler(RequestValidationError)
    async def validation_error(request, exc):
        return JSONResponse(status_code=400, content={"detail": "Некорректные входные параметры"})

    return application


app = create_app()
