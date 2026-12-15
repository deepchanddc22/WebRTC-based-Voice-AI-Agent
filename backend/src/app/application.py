from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from src.config.settings import Settings
from src.helper.exception_handlers import register_exception_handlers
from src.routes.register_route import register_routes


def create_app(settings: Settings) -> FastAPI:
    app = FastAPI(title="VoiceBot API")
    app.state.sessions = []

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_allowed_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    register_exception_handlers(app)
    register_routes(app)

    return app
