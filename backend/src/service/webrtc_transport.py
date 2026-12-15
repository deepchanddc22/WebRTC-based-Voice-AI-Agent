import asyncio
from collections.abc import Awaitable, Callable

from aiortc import MediaStreamTrack, RTCPeerConnection, RTCSessionDescription
from aiortc.mediastreams import MediaStreamError
from av import AudioFrame

from src.utils.audio import Pcm16Resampler

STT_SAMPLE_RATE = 16000


class WebRtcTransport:
    def __init__(self, on_audio: Callable[[bytes], Awaitable[None]]) -> None:
        self.on_audio = on_audio
        self.peer = RTCPeerConnection()
        self.tasks: set[asyncio.Task[None]] = set()
        self.peer.on("track", self.handle_track)

    def handle_track(self, track: MediaStreamTrack) -> None:
        if track.kind == "audio":
            task = asyncio.create_task(self.read_audio(track))
            self.tasks.add(task)
            task.add_done_callback(self.tasks.discard)

    async def read_audio(self, track: MediaStreamTrack) -> None:
        resampler: Pcm16Resampler | None = None
        try:
            while True:
                frame = await track.recv()
                if not isinstance(frame, AudioFrame):
                    continue
                if resampler is None:
                    channels = len(frame.layout.channels)
                    resampler = Pcm16Resampler(frame.sample_rate, STT_SAMPLE_RATE, channels)
                await self.on_audio(resampler.process(frame.to_ndarray().tobytes()))
        except MediaStreamError:
            return

    async def accept_offer(self, sdp: str, offer_type: str) -> RTCSessionDescription:
        await self.peer.setRemoteDescription(RTCSessionDescription(sdp=sdp, type=offer_type))
        await self.peer.setLocalDescription(await self.peer.createAnswer())

        return self.peer.localDescription

    async def close(self) -> None:
        for task in self.tasks:
            task.cancel()
        await self.peer.close()
