import asyncio
import json
import logging
from collections.abc import AsyncIterator
from typing import Any
from urllib.parse import urlencode

from websockets.asyncio.client import ClientConnection, connect

AURA_URL = "wss://api.deepgram.com/v1/speak"
TTS_SAMPLE_RATE = 24000
CLEAR_TIMEOUT_SECONDS = 2

logger = logging.getLogger(__name__)


class TtsService:
    def __init__(
        self,
        api_key: str,
        url: str = AURA_URL,
        model: str = "aura-2-thalia-en",
        sample_rate: int = TTS_SAMPLE_RATE,
    ) -> None:
        self.api_key = api_key
        self.url = url
        self.model = model
        self.sample_rate = sample_rate
        self.connection: ClientConnection | None = None

    async def connect(self) -> None:
        if not self.api_key:
            raise RuntimeError("DEEPGRAM_API_KEY is not set")

        query = urlencode(
            {"model": self.model, "encoding": "linear16", "sample_rate": self.sample_rate}
        )
        headers = {"Authorization": f"Token {self.api_key}"}
        self.connection = await connect(f"{self.url}?{query}", additional_headers=headers)

    async def send_text(self, text: str) -> None:
        await self.send_message({"type": "Speak", "text": text})

    async def flush(self) -> None:
        await self.send_message({"type": "Flush"})

    async def receive_audio(self) -> AsyncIterator[bytes]:
        connection = self.require_connection()

        async for raw in connection:
            if isinstance(raw, bytes):
                yield raw
                continue

            message: dict[str, Any] = json.loads(raw)
            logger.debug("Aura message type=%s", message.get("type"))
            if message.get("type") == "Flushed":
                return

    async def clear(self) -> None:
        await self.send_message({"type": "Clear"})
        connection = self.require_connection()
        try:
            async with asyncio.timeout(CLEAR_TIMEOUT_SECONDS):
                async for raw in connection:
                    if isinstance(raw, str) and json.loads(raw).get("type") == "Cleared":
                        return
        except TimeoutError:
            logger.warning("Aura did not confirm Clear, reconnecting")
            await self.close()
            await self.connect()

    async def close(self) -> None:
        if self.connection is not None:
            await self.connection.close()
            self.connection = None

    async def send_message(self, message: dict[str, str]) -> None:
        await self.require_connection().send(json.dumps(message))

    def require_connection(self) -> ClientConnection:
        if self.connection is None:
            raise RuntimeError("TTS connection is not open")

        return self.connection
