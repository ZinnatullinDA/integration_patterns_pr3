from contextlib import asynccontextmanager
import httpx
from fastapi import FastAPI
from app.config import Settings
from app.clients.warehouse_client import WarehouseClient
from app.api.work_orders import router


def create_app(settings: Settings | None = None,
               transport: httpx.AsyncBaseTransport | None = None) -> FastAPI:
    config = settings or Settings()

    @asynccontextmanager
    async def lifespan(application: FastAPI):
        async with httpx.AsyncClient(base_url=str(config.warehouse_base_url),
                                    transport=transport) as http:
            application.state.warehouse = WarehouseClient(http)
            yield

    application = FastAPI(title="Сервис заявок", lifespan=lifespan)
    application.include_router(router)
    return application


app = create_app()
