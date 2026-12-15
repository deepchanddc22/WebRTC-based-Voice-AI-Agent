import asyncio
from collections.abc import AsyncIterator

import pytest
from aiortc import RTCPeerConnection
from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage

from src.model.turn_event import TurnEvent
from src.service.agent_service import AgentService
from src.service.stt_service import SttService
from src.service.tts_service import TtsService
from src.service.voice_session_service import STT_CHUNK_BYTES, VoiceSessionService
from tests.test_webrtc_transport import SineTrack


def make_agent(*replies: str) -> AgentService:
    model = GenericFakeChatModel(messages=iter([AIMessage(reply) for reply in replies]))

    return AgentService(model, "Be brief.")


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


class FakeTts(TtsService):
    def __init__(self) -> None:
        super().__init__("fake-key")
        self.spoken: list[str] = []
        self.flushed = False
        self.flush_count = 0
        self.is_open = False

    async def connect(self) -> None:
        self.is_open = True

    async def send_text(self, text: str) -> None:
        self.spoken.append(text)

    async def flush(self) -> None:
        self.flushed = True
        self.flush_count += 1

    async def receive_audio(self) -> AsyncIterator[bytes]:
        for _ in range(3):
            yield b"\x00\x00" * 2400

    async def close(self) -> None:
        self.is_open = False


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.mark.anyio
async def test_mic_audio_reaches_stt_in_80ms_chunks() -> None:
    stt = FakeStt()
    session = VoiceSessionService(stt, FakeTts(), make_agent())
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
    session = VoiceSessionService(stt, FakeTts(), make_agent())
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


@pytest.mark.anyio
async def test_speak_sends_text_and_queues_audio_frames() -> None:
    tts = FakeTts()
    session = VoiceSessionService(FakeStt(), tts, make_agent())

    await session.speak("Hello there")

    assert tts.spoken == ["Hello there"]
    assert tts.flushed
    assert session.transport.outgoing.queued_frames >= 14
    await session.stop()
    assert not tts.is_open


@pytest.mark.anyio
async def test_end_of_turn_runs_agent_and_speaks_each_sentence() -> None:
    tts = FakeTts()
    agent = make_agent("It is sunny today. Do you want a forecast for tomorrow?")
    session = VoiceSessionService(FakeStt(), tts, agent)

    await session.reply("What is the weather?")

    assert tts.spoken == ["It is sunny today.", "Do you want a forecast for tomorrow?"]
    assert tts.flush_count == 2
    assert session.transport.outgoing.queued_frames >= 28
    state = await agent.graph.aget_state({"configurable": {"thread_id": session.session_id}})
    assert state.values["messages"][0].content == "What is the weather?"
    await session.stop()


@pytest.mark.anyio
async def test_end_of_turn_event_starts_a_reply() -> None:
    stt = FakeStt()
    stt.turn_events = [TurnEvent(event="EndOfTurn", transcript="Hello there")]
    tts = FakeTts()
    session = VoiceSessionService(stt, tts, make_agent("Hi, how can I help you today?"))
    stt.release_events.set()

    await session.forward_transcripts()
    assert session.reply_task is not None
    await session.reply_task

    assert tts.spoken == ["Hi, how can I help you today?"]
    await session.stop()


@pytest.mark.anyio
async def test_agent_failure_does_not_crash_the_session() -> None:
    session = VoiceSessionService(FakeStt(), FakeTts(), make_agent())

    await session.reply("anything")

    assert session.transport.outgoing.queued_frames == 0
    await session.stop()


@pytest.mark.anyio
async def test_reply_sends_state_and_reply_events_in_order() -> None:
    session = VoiceSessionService(
        FakeStt(), FakeTts(), make_agent("It is sunny today. Bring a hat.")
    )
    sent: list[str] = []
    session.transport.channel = type("Open", (), {"readyState": "open", "send": sent.append})()  # type: ignore[assignment]

    session.start_reply("Weather?")
    assert session.reply_task is not None
    await session.reply_task

    replies = [message for message in sent if '"type":"reply"' in message]
    states = [message for message in sent if '"type":"state"' in message]
    assert replies == [
        '{"type":"reply","text":"It is sunny today."}',
        '{"type":"reply","text":"Bring a hat."}',
    ]
    assert states == [
        '{"type":"state","state":"thinking"}',
        '{"type":"state","state":"speaking"}',
        '{"type":"state","state":"listening"}',
    ]
    await session.stop()
