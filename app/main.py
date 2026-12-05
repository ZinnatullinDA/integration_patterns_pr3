from fastapi import FastAPI


def create_app() -> FastAPI:
    return FastAPI(title="Сервис заявок")


app = create_app()
