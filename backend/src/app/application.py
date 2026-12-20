import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pinecone.db_data import IndexAsyncio
from redis.asyncio import Redis

from src.config.settings import Settings
from src.database.database import create_engine, create_session_factory, create_tables
from src.helper.embedder import Embedder
from src.helper.exception_handlers import register_exception_handlers
from src.helper.pinecone_index import open_index
from src.logger.setup import configure_logging
from src.repository.chat_memory_repository import ChatMemoryRepository
from src.repository.history_repository import HistoryRepository
from src.repository.knowledge_repository import KnowledgeRepository
from src.routes.register_route import register_routes
from src.service.knowledge_service import KnowledgeService
from src.service.turn_service import TurnService

TURN_REQUEST_TIMEOUT_SECONDS = 5.0


async def stop_all_sessions(app: FastAPI) -> None:
    sessions = list(app.state.sessions.values())
    await asyncio.gather(*(session.stop() for session in sessions))


async def create_knowledge_service(settings: Settings, index: IndexAsyncio) -> KnowledgeService:
    embedder = await Embedder.load()
    repository = KnowledgeRepository(index)

    return KnowledgeService(repository, embedder, settings.rag_top_k, settings.rag_min_similarity)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings: Settings = app.state.settings
    redis = Redis.from_url(settings.redis_url)
    engine = create_engine(settings.database_url)
    pinecone_key = settings.pinecone_api_key.get_secret_value()
    http_client = httpx.AsyncClient(timeout=TURN_REQUEST_TIMEOUT_SECONDS)
    try:
        await redis.ping()
        await create_tables(engine)
        ttl_seconds = settings.memory_ttl_minutes * 60
        app.state.memory = ChatMemoryRepository(redis, ttl_seconds, settings.max_context_messages)
        app.state.history = HistoryRepository(create_session_factory(engine))
        app.state.turn = TurnService(
            http_client,
            settings.cloudflare_turn_key_id,
            settings.cloudflare_turn_api_token.get_secret_value(),
            settings.turn_credential_ttl_seconds,
        )
        async with open_index(
            pinecone_key, settings.pinecone_index_name, settings.pinecone_index_host
        ) as index:
            app.state.knowledge = await create_knowledge_service(settings, index)
            yield
    finally:
        await stop_all_sessions(app)
        await http_client.aclose()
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
