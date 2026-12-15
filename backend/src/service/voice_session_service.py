import asyncio
import logging
import uuid
from collections.abc import AsyncIterator

from aiortc import RTCSessionDescription

from src.model.voice_event import AgentState, ReplyEvent, StateEvent, TranscriptEvent, VoiceEvent
from src.service.agent_service import AgentService
from src.service.stt_service import SttService
from src.service.tts_service import TtsService
from src.service.webrtc_transport import WebRtcTransport
from src.utils.sentence_chunker import chunk_sentences

logger = logging.getLogger(__name__)

STT_CHUNK_BYTES = 2560


class VoiceSessionService:
    def __init__(self, stt: SttService, tts: TtsService, agent: AgentService) -> None:
        self.session_id = uuid.uuid4().hex
        self.agent = agent
        self.stt = stt
        self.tts = tts
        self.transport = WebRtcTransport(self.handle_audio)
        self.audio_buffer = b""
        self.listen_task: asyncio.Task[None] | None = None
        self.reply_task: asyncio.Task[None] | None = None
        self.state: AgentState = "listening"

    async def start(self, sdp: str, offer_type: str) -> RTCSessionDescription:
        await self.stt.connect()
        await self.tts.connect()
        self.listen_task = asyncio.create_task(self.forward_transcripts())

        return await self.transport.accept_offer(sdp, offer_type)

    async def handle_audio(self, pcm: bytes) -> None:
        self.audio_buffer += pcm
        while len(self.audio_buffer) >= STT_CHUNK_BYTES:
            chunk = self.audio_buffer[:STT_CHUNK_BYTES]
            self.audio_buffer = self.audio_buffer[STT_CHUNK_BYTES:]
            await self.stt.send_audio(chunk)

    async def forward_transcripts(self) -> None:
        async for event in self.stt.receive_turn_events():
            if event.transcript and self.transport.is_channel_open:
                is_final = event.event == "EndOfTurn"
                self.notify(TranscriptEvent(text=event.transcript, is_final=is_final))
            if event.event == "EndOfTurn" and event.transcript:
                self.start_reply(event.transcript)

    def start_reply(self, text: str) -> None:
        if self.reply_task is not None and not self.reply_task.done():
            logger.warning("Ignoring a new turn while a reply is still playing")
            return
        self.set_state("thinking")
        self.reply_task = asyncio.create_task(self.reply(text))

    def notify(self, event: VoiceEvent) -> None:
        if self.transport.is_channel_open:
            self.transport.send_event(event)

    def set_state(self, state: AgentState) -> None:
        if state != self.state:
            self.state = state
            self.notify(StateEvent(state=state))

    async def reply(self, text: str) -> None:
        try:
            tokens = self.agent.stream_reply(self.session_id, text)
            await self.play(chunk_sentences(tokens))
        except Exception:
            logger.exception("Reply failed")
        finally:
            self.set_state("listening")

    async def speak(self, text: str) -> None:
        async def single() -> AsyncIterator[str]:
            yield text

        await self.play(single())
        self.set_state("listening")

    async def play(self, sentences: AsyncIterator[str]) -> None:
        flushes: asyncio.Queue[bool] = asyncio.Queue()
        player = asyncio.create_task(self.play_audio(flushes))
        try:
            async for sentence in sentences:
                await self.tts.send_text(sentence)
                self.notify(ReplyEvent(text=sentence))
                await self.tts.flush()
                flushes.put_nowait(True)
            flushes.put_nowait(False)
            await player
        except BaseException:
            player.cancel()
            raise
        finally:
            self.transport.finish_audio()

    async def play_audio(self, flushes: asyncio.Queue[bool]) -> None:
        while await flushes.get():
            async for chunk in self.tts.receive_audio():
                self.set_state("speaking")
                self.transport.send_audio(chunk)

    async def stop(self) -> None:
        for task in (self.listen_task, self.reply_task):
            if task is not None:
                task.cancel()
        await self.transport.close()
        await self.stt.close()
        await self.tts.close()
