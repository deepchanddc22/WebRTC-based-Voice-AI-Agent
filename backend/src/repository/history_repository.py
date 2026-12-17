from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from src.model.history import Role
from src.model.history_table import ConversationRow, MessageRow


class HistoryRepository:
    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self.session_factory = session_factory

    async def start_conversation(self, session_id: str) -> None:
        async with self.session_factory.begin() as session:
            session.add(ConversationRow(session_id=session_id))

    async def add_message(self, session_id: str, role: Role, text: str) -> None:
        async with self.session_factory.begin() as session:
            session.add(MessageRow(session_id=session_id, role=role, text=text))

    async def end_conversation(self, session_id: str) -> None:
        async with self.session_factory.begin() as session:
            await session.execute(
                update(ConversationRow)
                .where(ConversationRow.session_id == session_id)
                .values(ended_at=func.now())
            )

    async def list_conversations(self, limit: int) -> list[ConversationRow]:
        async with self.session_factory() as session:
            query = select(ConversationRow).order_by(ConversationRow.started_at.desc())
            result = await session.scalars(query.limit(limit))

            return list(result)

    async def list_messages(self, session_id: str) -> list[MessageRow] | None:
        async with self.session_factory() as session:
            if await session.get(ConversationRow, session_id) is None:
                return None
            query = select(MessageRow).where(MessageRow.session_id == session_id)
            result = await session.scalars(query.order_by(MessageRow.id))

            return list(result)
