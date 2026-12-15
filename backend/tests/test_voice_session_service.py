import asyncio
from collections.abc import AsyncIterator

import pytest
from aiortc import RTCPeerConnection

from src.model.turn_event import TurnEvent
from src.service.stt_service import SttService
from src.service.voice_session_service import STT_CHUNK_BYTES, VoiceSessionService
from tests.test_webrtc_transport import SineTrack


class FakeStt(SttService):
    def __init__(self) -> None:
        super().__init__("fake-key")
        self.chunks: list[bytes] = []
        self.is_open = False
        self.enough_audio = asyncio.Event()
        self.release_events = asyncio.Event()
        self.turn_events: list[TurnEvent] = []

    async def connect(self) -> None:
        self.is_open = True

    async def send_audio(self, pcm: bytes) -> None:
        self.chunks.append(pcm)
        if len(self.chunks) >= 3:
            self.enough_audio.set()

    async def receive_turn_events(self) -> AsyncIterator[TurnEvent]:
        await self.release_events.wait()
        for event in self.turn_events:
            yield event

    async def close(self) -> None:
        self.is_open = False


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.mark.anyio
async def test_mic_audio_reaches_stt_in_80ms_chunks() -> None:
    stt = FakeStt()
    session = VoiceSessionService(stt)
    client = RTCPeerConnection()
    client.addTrack(SineTrack())
    await client.setLocalDescription(await client.createOffer())

    answer = await session.start(client.localDescription.sdp, client.localDescription.type)
    await client.setRemoteDescription(answer)
    await asyncio.wait_for(stt.enough_audio.wait(), timeout=10)

    assert stt.is_open
    assert {len(chunk) for chunk in stt.chunks} == {STT_CHUNK_BYTES}
    await session.stop()
    await client.close()
    assert not stt.is_open


@pytest.mark.anyio
async def test_transcripts_are_sent_on_data_channel() -> None:
    stt = FakeStt()
    stt.turn_events = [
        TurnEvent(event="StartOfTurn"),
        TurnEvent(event="Update", transcript="hel"),
        TurnEvent(event="EndOfTurn", transcript="hello"),
    ]
    session = VoiceSessionService(stt)
    messages: asyncio.Queue[str] = asyncio.Queue()
    channel_ready = asyncio.Event()
    session.transport.peer.on("datachannel", lambda _: channel_ready.set())
    client = RTCPeerConnection()
    client.createDataChannel("events").on("message", messages.put_nowait)
    await client.setLocalDescription(await client.createOffer())

    answer = await session.start(client.localDescription.sdp, client.localDescription.type)
    await client.setRemoteDescription(answer)
    await asyncio.wait_for(channel_ready.wait(), timeout=10)
    stt.release_events.set()

    first = await asyncio.wait_for(messages.get(), timeout=10)
    second = await asyncio.wait_for(messages.get(), timeout=10)
    assert first == '{"type":"transcript","text":"hel","is_final":false}'
    assert second == '{"type":"transcript","text":"hello","is_final":true}'
    await session.stop()
    await client.close()
