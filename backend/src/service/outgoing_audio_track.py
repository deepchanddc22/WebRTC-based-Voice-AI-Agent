import asyncio
import fractions
import time

from aiortc import MediaStreamTrack
from aiortc.mediastreams import MediaStreamError
from av import AudioFrame

from src.utils.audio import OUTGOING_FRAME_BYTES, OUTGOING_SAMPLE_RATE

FRAME_SAMPLES = OUTGOING_FRAME_BYTES // 2
FRAME_SECONDS = FRAME_SAMPLES / OUTGOING_SAMPLE_RATE
SILENCE = bytes(OUTGOING_FRAME_BYTES)


class OutgoingAudioTrack(MediaStreamTrack):
    kind = "audio"

    def __init__(self) -> None:
        super().__init__()
        self.frames: asyncio.Queue[bytes] = asyncio.Queue()
        self.pts = 0
        self.started_at: float | None = None

    def push_frame(self, frame: bytes) -> None:
        if len(frame) != OUTGOING_FRAME_BYTES:
            raise ValueError(f"Frame must be {OUTGOING_FRAME_BYTES} bytes")

        self.frames.put_nowait(frame)

    def clear_frames(self) -> None:
        while not self.frames.empty():
            self.frames.get_nowait()

    @property
    def queued_frames(self) -> int:
        return self.frames.qsize()

    async def recv(self) -> AudioFrame:
        if self.readyState != "live":
            raise MediaStreamError

        if self.started_at is None:
            self.started_at = time.monotonic()
        wait = self.started_at + self.pts / OUTGOING_SAMPLE_RATE - time.monotonic()
        if wait > 0:
            await asyncio.sleep(wait)

        data = self.frames.get_nowait() if not self.frames.empty() else SILENCE
        frame = AudioFrame(format="s16", layout="mono", samples=FRAME_SAMPLES)
        frame.planes[0].update(data)
        frame.sample_rate = OUTGOING_SAMPLE_RATE
        frame.pts = self.pts
        frame.time_base = fractions.Fraction(1, OUTGOING_SAMPLE_RATE)
        self.pts += FRAME_SAMPLES

        return frame
