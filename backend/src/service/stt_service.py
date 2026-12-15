from urllib.parse import urlencode

from websockets.asyncio.client import ClientConnection, connect

FLUX_URL = "wss://api.deepgram.com/v2/listen"


class SttService:
    def __init__(self, api_key: str, url: str = FLUX_URL, sample_rate: int = 16000) -> None:
        self.api_key = api_key
        self.url = url
        self.sample_rate = sample_rate
        self.connection: ClientConnection | None = None

    async def connect(self) -> None:
        if not self.api_key:
            raise RuntimeError("DEEPGRAM_API_KEY is not set")

        query = urlencode(
            {
                "model": "flux-general-en",
                "encoding": "linear16",
                "sample_rate": self.sample_rate,
                "eot_threshold": 0.7,
                "eot_timeout_ms": 5000,
            }
        )
        headers = {"Authorization": f"Token {self.api_key}"}
        self.connection = await connect(f"{self.url}?{query}", additional_headers=headers)

    async def send_audio(self, pcm: bytes) -> None:
        if self.connection is None:
            raise RuntimeError("STT connection is not open")

        await self.connection.send(pcm)

    async def close(self) -> None:
        if self.connection is not None:
            await self.connection.close()
            self.connection = None
