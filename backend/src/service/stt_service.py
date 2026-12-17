import json
import logging
from collections.abc import AsyncIterator
from typing import Any
from urllib.parse import urlencode

from websockets.asyncio.client import ClientConnection, connect

from src.model.turn_event import TurnEvent

FLUX_URL = "wss://api.deepgram.com/v2/listen"

logger = logging.getLogger(__name__)


class SttService:
    def __init__(
        self,
        api_key: str,
        url: str = FLUX_URL,
        sample_rate: int = 16000,
        eot_threshold: float = 0.7,
        eot_timeout_ms: int = 5000,
    ) -> None:
        self.api_key = api_key
        self.url = url
        self.sample_rate = sample_rate
        self.eot_threshold = eot_threshold
        self.eot_timeout_ms = eot_timeout_ms
        self.connection: ClientConnection | None = None

    async def connect(self) -> None:
        if not self.api_key:
            raise RuntimeError("DEEPGRAM_API_KEY is not set")

        query = urlencode(
            {
                "model": "flux-general-en",
                "encoding": "linear16",
                "sample_rate": self.sample_rate,
                "eot_threshold": self.eot_threshold,
                "eot_timeout_ms": self.eot_timeout_ms,
            }
        )
        headers = {"Authorization": f"Token {self.api_key}"}
        self.connection = await connect(f"{self.url}?{query}", additional_headers=headers)

    async def send_audio(self, pcm: bytes) -> None:
        if self.connection is None:
            raise RuntimeError("STT connection is not open")

        await self.connection.send(pcm)

    async def receive_messages(self) -> AsyncIterator[dict[str, Any]]:
        if self.connection is None:
            raise RuntimeError("STT connection is not open")

        async for raw in self.connection:
            message: dict[str, Any] = json.loads(raw)
            logger.debug("Flux message type=%s event=%s", message.get("type"), message.get("event"))
            yield message

    async def receive_turn_events(self) -> AsyncIterator[TurnEvent]:
        async for message in self.receive_messages():
            if message.get("type") == "TurnInfo":
                yield TurnEvent.model_validate(message)

    async def close(self) -> None:
        if self.connection is not None:
            await self.connection.close()
            self.connection = None
