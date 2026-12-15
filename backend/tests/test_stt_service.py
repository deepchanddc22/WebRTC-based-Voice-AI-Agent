import pytest
from websockets.asyncio.server import ServerConnection, serve

from src.service.stt_service import SttService

received: dict[str, object] = {}


async def record_connection(connection: ServerConnection) -> None:
    received["path"] = connection.request.path
    received["auth"] = connection.request.headers["Authorization"]
    received["audio"] = await connection.recv()


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.mark.anyio
async def test_connect_sends_auth_query_and_audio() -> None:
    async with serve(record_connection, "localhost", 0) as server:
        port = server.sockets[0].getsockname()[1]
        service = SttService("test-key", url=f"ws://localhost:{port}")
        await service.connect()
        await service.send_audio(b"\x01\x02")
        await service.close()

    assert received["auth"] == "Token test-key"
    assert "model=flux-general-en" in str(received["path"])
    assert "encoding=linear16" in str(received["path"])
    assert "sample_rate=16000" in str(received["path"])
    assert received["audio"] == b"\x01\x02"
    assert service.connection is None


@pytest.mark.anyio
async def test_connect_without_key_fails() -> None:
    with pytest.raises(RuntimeError, match="DEEPGRAM_API_KEY"):
        await SttService("").connect()


@pytest.mark.anyio
async def test_send_before_connect_fails() -> None:
    with pytest.raises(RuntimeError, match="not open"):
        await SttService("key").send_audio(b"x")
