from fastapi import FastAPI
from app.api.work_orders import router


def create_app() -> FastAPI:
    application = FastAPI(title="Сервис заявок")
    application.include_router(router)
    return application


app = create_app()
