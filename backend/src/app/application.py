import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from src.config.settings import Settings
from src.helper.exception_handlers import register_exception_handlers
from src.logger.setup import configure_logging
from src.routes.register_route import register_routes


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    yield
    await asyncio.gather(*(session.stop() for session in list(app.state.sessions.values())))


def create_app(settings: Settings) -> FastAPI:
    configure_logging()
    app = FastAPI(title="VoiceBot API", lifespan=lifespan)
    app.state.sessions = {}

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
