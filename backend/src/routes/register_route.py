from fastapi import FastAPI

from src.controller import (
    health_controller,
    history_controller,
    knowledge_controller,
    webrtc_controller,
)


def register_routes(app: FastAPI) -> None:
    app.include_router(health_controller.router)
    app.include_router(webrtc_controller.router)
    app.include_router(history_controller.router)
    app.include_router(knowledge_controller.router)
