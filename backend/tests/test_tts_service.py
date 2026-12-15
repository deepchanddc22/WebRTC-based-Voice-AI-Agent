import json

import pytest
from websockets.asyncio.server import ServerConnection, serve

from src.service.tts_service import TtsService

received: dict[str, object] = {}


async def fake_aura(connection: ServerConnection) -> None:
    received["path"] = connection.request.path
    received["auth"] = connection.request.headers["Authorization"]
    await connection.send('{"type": "Metadata", "request_id": "x"}')
    messages = [json.loads(await connection.recv()) for _ in range(2)]
    received["messages"] = messages
    await connection.send(b"\x01\x02")
    await connection.send(b"\x03\x04")
    await connection.send('{"type": "Flushed", "sequence_id": 1}')
    await connection.send(b"after-flush")


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.mark.anyio
async def test_speak_flush_and_receive_audio_until_flushed() -> None:
    async with serve(fake_aura, "localhost", 0) as server:
        port = server.sockets[0].getsockname()[1]
        service = TtsService("test-key", url=f"ws://localhost:{port}")
        await service.connect()
        await service.send_text("Hello there.")
        await service.flush()

        audio = [chunk async for chunk in service.receive_audio()]

        assert audio == [b"\x01\x02", b"\x03\x04"]
        after = [chunk async for chunk in service.receive_audio()]
        assert after == [b"after-flush"]
        await service.close()

    assert received["auth"] == "Token test-key"
    assert "model=aura-2-thalia-en" in str(received["path"])
    assert "encoding=linear16" in str(received["path"])
    assert "sample_rate=24000" in str(received["path"])
    assert received["messages"] == [{"type": "Speak", "text": "Hello there."}, {"type": "Flush"}]
    assert service.connection is None


@pytest.mark.anyio
async def test_connect_without_key_fails() -> None:
    with pytest.raises(RuntimeError, match="DEEPGRAM_API_KEY"):
        await TtsService("").connect()


@pytest.mark.anyio
async def test_use_before_connect_fails() -> None:
    with pytest.raises(RuntimeError, match="not open"):
        await TtsService("key").send_text("hi")
    with pytest.raises(RuntimeError, match="not open"):
        await anext(TtsService("key").receive_audio())
