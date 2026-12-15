import asyncio
from collections.abc import Awaitable, Callable

from aiortc import MediaStreamTrack, RTCDataChannel, RTCPeerConnection, RTCSessionDescription
from aiortc.mediastreams import MediaStreamError
from av import AudioFrame

from src.model.voice_event import VoiceEvent
from src.utils.audio import Pcm16Resampler

STT_SAMPLE_RATE = 16000


class WebRtcTransport:
    def __init__(self, on_audio: Callable[[bytes], Awaitable[None]]) -> None:
        self.on_audio = on_audio
        self.peer = RTCPeerConnection()
        self.channel: RTCDataChannel | None = None
        self.tasks: set[asyncio.Task[None]] = set()
        self.peer.on("track", self.handle_track)
        self.peer.on("datachannel", self.handle_channel)

    def handle_track(self, track: MediaStreamTrack) -> None:
        if track.kind == "audio":
            task = asyncio.create_task(self.read_audio(track))
            self.tasks.add(task)
            task.add_done_callback(self.tasks.discard)

    def handle_channel(self, channel: RTCDataChannel) -> None:
        self.channel = channel

    @property
    def is_channel_open(self) -> bool:
        return self.channel is not None and self.channel.readyState == "open"

    def send_event(self, event: VoiceEvent) -> None:
        if self.channel is None or not self.is_channel_open:
            raise RuntimeError("Data channel is not open")

        self.channel.send(event.model_dump_json())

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
