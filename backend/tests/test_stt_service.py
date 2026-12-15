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


async def send_two_messages(connection: ServerConnection) -> None:
    await connection.send('{"type": "Connected"}')
    await connection.send('{"type": "TurnInfo", "event": "EndOfTurn", "transcript": "hi"}')


@pytest.mark.anyio
async def test_receive_messages_yields_json_and_logs_events(
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level("INFO")
    async with serve(send_two_messages, "localhost", 0) as server:
        port = server.sockets[0].getsockname()[1]
        service = SttService("test-key", url=f"ws://localhost:{port}")
        await service.connect()
        messages = [message async for message in service.receive_messages()]
        await service.close()

    assert [message["type"] for message in messages] == ["Connected", "TurnInfo"]
    assert messages[1]["transcript"] == "hi"
    assert "type=TurnInfo event=EndOfTurn" in caplog.text


@pytest.mark.anyio
async def test_receive_before_connect_fails() -> None:
    with pytest.raises(RuntimeError, match="not open"):
        await anext(SttService("key").receive_messages())


async def send_mixed_messages(connection: ServerConnection) -> None:
    await connection.send('{"type": "Connected"}')
    await connection.send('{"type": "TurnInfo", "event": "Update", "transcript": "hel", "x": 1}')
    await connection.send('{"type": "TurnInfo", "event": "EndOfTurn", "transcript": "hello"}')


@pytest.mark.anyio
async def test_receive_turn_events_yields_only_turn_info() -> None:
    async with serve(send_mixed_messages, "localhost", 0) as server:
        port = server.sockets[0].getsockname()[1]
        service = SttService("test-key", url=f"ws://localhost:{port}")
        await service.connect()
        events = [event async for event in service.receive_turn_events()]
        await service.close()

    assert [event.event for event in events] == ["Update", "EndOfTurn"]
    assert events[1].transcript == "hello"
