import asyncio
import logging
import uuid
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import suppress

from aiortc import RTCSessionDescription
from websockets.exceptions import ConnectionClosed

from src.model.history import Role
from src.model.voice_event import (
    AgentState,
    ErrorEvent,
    InterruptEvent,
    ReplyEvent,
    StateEvent,
    TimingsEvent,
    TranscriptEvent,
    VoiceEvent,
)
from src.model.webrtc import IceServer
from src.repository.history_repository import HistoryRepository
from src.service.agent_service import AgentService
from src.service.outgoing_audio_track import FRAME_SECONDS
from src.service.stt_service import SttService
from src.service.tts_service import TtsService
from src.service.webrtc_transport import WebRtcTransport
from src.utils.reply_progress import ReplyProgress
from src.utils.sentence_chunker import chunk_sentences
from src.utils.turn_timings import TurnTimings

logger = logging.getLogger(__name__)

STT_CHUNK_BYTES = 2560
ANSWER_FAILED_MESSAGE = "The assistant could not answer. Please try again."
CONNECTION_LOST_MESSAGE = "Lost connection to the voice service."


class VoiceSessionService:
    def __init__(
        self,
        stt: SttService,
        tts: TtsService,
        agent: AgentService,
        history: HistoryRepository,
        interrupt_min_words: int,
        on_closed: Callable[[str], object],
        ice_servers: list[IceServer],
    ) -> None:
        self.session_id = uuid.uuid4().hex
        self.agent = agent
        self.history = history
        self.stt = stt
        self.tts = tts
        self.interrupt_min_words = interrupt_min_words
        self.on_closed = on_closed
        self.transport = WebRtcTransport(self.handle_audio, self.handle_disconnected, ice_servers)
        self.audio_buffer = b""
        self.listen_task: asyncio.Task[None] | None = None
        self.reply_task: asyncio.Task[None] | None = None
        self.shutdown_task: asyncio.Task[None] | None = None
        self.state: AgentState = "listening"
        self.progress = ReplyProgress(tts.sample_rate)
        self.timings = TurnTimings()
        self.is_stopped = False

    async def start(self, sdp: str, offer_type: str) -> RTCSessionDescription:
        await self.record(self.history.start_conversation(self.session_id))
        await self.stt.connect()
        await self.tts.connect()
        self.listen_task = asyncio.create_task(self.forward_transcripts())
        self.listen_task.add_done_callback(self.handle_listener_done)

        return await self.transport.accept_offer(sdp, offer_type)

    async def handle_audio(self, pcm: bytes) -> None:
        self.audio_buffer += pcm
        while len(self.audio_buffer) >= STT_CHUNK_BYTES:
            chunk = self.audio_buffer[:STT_CHUNK_BYTES]
            self.audio_buffer = self.audio_buffer[STT_CHUNK_BYTES:]
            await self.stt.send_audio(chunk)

    async def forward_transcripts(self) -> None:
        async for event in self.stt.receive_turn_events():
            if self.state != "listening" and self.is_interruption(event.transcript):
                await self.interrupt()
            if event.transcript:
                is_final = event.event == "EndOfTurn"
                self.notify(TranscriptEvent(text=event.transcript, is_final=is_final))
            if event.event == "EndOfTurn" and event.transcript:
                self.start_reply(event.transcript)

    def is_interruption(self, transcript: str) -> bool:
        return len(transcript.split()) >= self.interrupt_min_words

    def start_reply(self, text: str) -> None:
        if self.reply_task is not None and not self.reply_task.done():
            logger.warning("Ignoring a new turn while a reply is still running")
            return
        self.timings = TurnTimings()
        self.progress = ReplyProgress(self.tts.sample_rate)
        self.set_state("thinking")
        self.reply_task = asyncio.create_task(self.run_reply(text))

    def notify(self, event: VoiceEvent) -> None:
        if self.transport.is_channel_open:
            self.transport.send_event(event)

    def set_state(self, state: AgentState) -> None:
        if state != self.state:
            self.state = state
            self.notify(StateEvent(state=state))

    async def run_reply(self, text: str) -> None:
        try:
            await self.save_message("user", text)
            tokens = self.mark_first_token(self.agent.stream_reply(self.session_id, text))
            await self.play(chunk_sentences(tokens))
            await self.save_reply(" ".join(self.progress.sentences))
        except ConnectionClosed:
            logger.exception("Voice service connection closed during a reply")
            self.fail(CONNECTION_LOST_MESSAGE)
        except Exception:
            logger.exception("Reply failed")
            self.notify(ErrorEvent(message=ANSWER_FAILED_MESSAGE))
        finally:
            self.set_state("listening")

    async def record(self, write: Awaitable[None]) -> None:
        try:
            await write
        except Exception:
            logger.exception("Could not save the conversation history")

    async def save_message(self, role: Role, text: str) -> None:
        if text:
            await self.record(self.history.add_message(self.session_id, role, text))

    async def save_reply(self, text: str) -> None:
        await self.save_message("assistant", text)
        await self.agent.remember_reply(self.session_id, text)

    async def mark_first_token(self, tokens: AsyncIterator[str]) -> AsyncIterator[str]:
        async for token in tokens:
            self.timings.mark("llm_first_token")
            yield token

    async def play(self, sentences: AsyncIterator[str]) -> None:
        flushes: asyncio.Queue[bool] = asyncio.Queue()
        player = asyncio.create_task(self.play_audio(flushes))
        try:
            async for sentence in sentences:
                self.progress.add_sentence(sentence)
                await self.tts.send_text(sentence)
                self.notify(ReplyEvent(text=sentence))
                await self.tts.flush()
                flushes.put_nowait(True)
            flushes.put_nowait(False)
            await player
        except BaseException:
            player.cancel()
            with suppress(asyncio.CancelledError):
                await player
            raise
        finally:
            self.transport.finish_audio()

    async def play_audio(self, flushes: asyncio.Queue[bool]) -> None:
        while await flushes.get():
            async for chunk in self.tts.receive_audio():
                self.timings.mark("tts_first_audio")
                self.set_state("speaking")
                self.progress.add_audio(len(chunk))
                self.transport.send_audio(chunk)
                self.report_first_audio()
            self.progress.end_sentence()

    def report_first_audio(self) -> None:
        if self.transport.outgoing.queued_frames == 0:
            return
        self.timings.mark("first_audio_sent")
        token = self.timings.get("llm_first_token")
        voice = self.timings.get("tts_first_audio")
        sent = self.timings.get("first_audio_sent")
        if token is None or voice is None or sent is None or self.timings.reported:
            return
        self.timings.reported = True
        logger.info(
            "Turn timings llm_first_token=%dms tts_first_audio=%dms first_audio_sent=%dms",
            token,
            voice,
            sent,
        )
        self.notify(
            TimingsEvent(
                llm_first_token_ms=token, tts_first_audio_ms=voice, first_audio_sent_ms=sent
            )
        )

    def played_seconds(self) -> float:
        queued = self.transport.outgoing.queued_frames * FRAME_SECONDS

        return max(0.0, self.progress.pushed_seconds - queued)

    async def interrupt(self) -> None:
        task = self.reply_task
        if task is None or task.done():
            return
        played = self.played_seconds()
        spoken = self.progress.spoken_text(played)
        task.cancel()
        with suppress(asyncio.CancelledError):
            await task
        self.transport.clear_playback()
        await self.tts.clear()
        await self.save_reply(spoken)
        self.notify(InterruptEvent(spoken_text=spoken))
        self.set_state("listening")
        logger.info("Interrupted after %.2fs, spoken=%r", played, spoken)

    def handle_listener_done(self, task: asyncio.Task[None]) -> None:
        if self.is_stopped or task.cancelled():
            return
        error = task.exception()
        if error is not None:
            logger.error("Speech recognition stopped", exc_info=error)
        self.fail(CONNECTION_LOST_MESSAGE)

    def handle_disconnected(self) -> None:
        self.begin_shutdown()

    def fail(self, message: str) -> None:
        self.notify(ErrorEvent(message=message))
        self.begin_shutdown()

    def begin_shutdown(self) -> None:
        if self.shutdown_task is None and not self.is_stopped:
            self.shutdown_task = asyncio.create_task(self.stop())

    async def stop(self) -> None:
        if self.is_stopped:
            return
        self.is_stopped = True
        for task in (self.listen_task, self.reply_task):
            if task is not None and task is not asyncio.current_task():
                task.cancel()
        await self.transport.close()
        await self.stt.close()
        await self.tts.close()
        await self.record(self.history.end_conversation(self.session_id))
        self.on_closed(self.session_id)
