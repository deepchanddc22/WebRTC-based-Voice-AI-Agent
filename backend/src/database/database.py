from sqlalchemy import make_url
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    pass


def create_engine(url: str) -> AsyncEngine:
    parsed = make_url(url).set(drivername="postgresql+asyncpg")
    needs_ssl = parsed.query.get("sslmode") in ("require", "verify-ca", "verify-full")
    query = {k: v for k, v in parsed.query.items() if k not in ("sslmode", "channel_binding")}
    connect_args = {"ssl": "require"} if needs_ssl else {}

    return create_async_engine(
        parsed.set(query=query), connect_args=connect_args, pool_pre_ping=True, pool_recycle=300
    )


def create_session_factory(engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    return async_sessionmaker(engine, expire_on_commit=False)


async def create_tables(engine: AsyncEngine) -> None:
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
