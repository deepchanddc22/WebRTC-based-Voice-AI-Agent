from redis.asyncio import Redis

from src.model.chat_message import ChatMessage
from src.model.history import Role


class ChatMemoryRepository:
    def __init__(self, redis: Redis, ttl_seconds: int, max_messages: int) -> None:
        self.redis = redis
        self.ttl_seconds = ttl_seconds
        self.max_messages = max_messages

    def make_key(self, session_id: str) -> str:
        return f"voicebot:chat:{session_id}"

    async def load(self, session_id: str) -> list[ChatMessage]:
        items = await self.redis.lrange(self.make_key(session_id), 0, -1)

        return [ChatMessage.model_validate_json(item) for item in items]

    async def add(self, session_id: str, role: Role, text: str) -> None:
        key = self.make_key(session_id)
        async with self.redis.pipeline(transaction=False) as pipe:
            pipe.rpush(key, ChatMessage(role=role, text=text).model_dump_json())
            pipe.ltrim(key, -self.max_messages, -1)
            pipe.expire(key, self.ttl_seconds)
            await pipe.execute()
