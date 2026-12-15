from fastapi import FastAPI

from src.controller import health_controller


def register_routes(app: FastAPI) -> None:
    app.include_router(health_controller.router)
