import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from redis.asyncio import Redis

from src.config.settings import Settings
from src.database.database import create_engine, create_session_factory, create_tables
from src.helper.exception_handlers import register_exception_handlers
from src.logger.setup import configure_logging
from src.repository.chat_memory_repository import ChatMemoryRepository
from src.repository.history_repository import HistoryRepository
from src.routes.register_route import register_routes


async def stop_all_sessions(app: FastAPI) -> None:
    sessions = list(app.state.sessions.values())
    await asyncio.gather(*(session.stop() for session in sessions))


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings: Settings = app.state.settings
    redis = Redis.from_url(settings.redis_url)
    engine = create_engine(settings.database_url)
    try:
        await redis.ping()
        await create_tables(engine)
        ttl_seconds = settings.memory_ttl_minutes * 60
        app.state.memory = ChatMemoryRepository(redis, ttl_seconds, settings.max_context_messages)
        app.state.history = HistoryRepository(create_session_factory(engine))
        yield
    finally:
        await stop_all_sessions(app)
        await redis.aclose()
        await engine.dispose()


def create_app(settings: Settings) -> FastAPI:
    configure_logging()
    app = FastAPI(title="VoiceBot API", lifespan=lifespan)
    app.state.settings = settings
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
