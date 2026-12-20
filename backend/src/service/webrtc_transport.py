import asyncio
from collections.abc import Awaitable, Callable

from aiortc import (
    MediaStreamTrack,
    RTCConfiguration,
    RTCDataChannel,
    RTCIceServer,
    RTCPeerConnection,
    RTCSessionDescription,
)
from aiortc.mediastreams import MediaStreamError
from av import AudioFrame

from src.model.voice_event import VoiceEvent
from src.model.webrtc import IceServer
from src.service.outgoing_audio_track import OutgoingAudioTrack
from src.utils.audio import OUTGOING_FRAME_BYTES, OUTGOING_SAMPLE_RATE, Pcm16Resampler, PcmFramer

STT_SAMPLE_RATE = 16000
TTS_SAMPLE_RATE = 24000


class WebRtcTransport:
    def __init__(
        self,
        on_audio: Callable[[bytes], Awaitable[None]],
        on_disconnected: Callable[[], None],
        ice_servers: list[IceServer],
    ) -> None:
        self.on_audio = on_audio
        self.on_disconnected = on_disconnected
        self.peer = RTCPeerConnection(self.create_configuration(ice_servers))
        self.channel: RTCDataChannel | None = None
        self.tasks: set[asyncio.Task[None]] = set()
        self.outgoing = OutgoingAudioTrack()
        self.playback_resampler = Pcm16Resampler(TTS_SAMPLE_RATE, OUTGOING_SAMPLE_RATE)
        self.playback_framer = PcmFramer(OUTGOING_FRAME_BYTES)
        self.peer.on("track", self.handle_track)
        self.peer.on("datachannel", self.handle_channel)
        self.peer.on("connectionstatechange", self.handle_connection_state)

    @staticmethod
    def create_configuration(ice_servers: list[IceServer]) -> RTCConfiguration | None:
        if not ice_servers:
            return None

        return RTCConfiguration(
            iceServers=[
                RTCIceServer(
                    urls=server.urls, username=server.username, credential=server.credential
                )
                for server in ice_servers
            ]
        )

    def handle_track(self, track: MediaStreamTrack) -> None:
        if track.kind == "audio":
            task = asyncio.create_task(self.read_audio(track))
            self.tasks.add(task)
            task.add_done_callback(self.tasks.discard)

    def handle_connection_state(self) -> None:
        if self.peer.connectionState in ("failed", "closed"):
            self.on_disconnected()

    def handle_channel(self, channel: RTCDataChannel) -> None:
        self.channel = channel

    @property
    def is_channel_open(self) -> bool:
        return self.channel is not None and self.channel.readyState == "open"

    def send_event(self, event: VoiceEvent) -> None:
        if self.channel is None or not self.is_channel_open:
            raise RuntimeError("Data channel is not open")

        self.channel.send(event.model_dump_json())

    def send_audio(self, pcm: bytes) -> None:
        for frame in self.playback_framer.push(self.playback_resampler.process(pcm)):
            self.outgoing.push_frame(frame)

    def finish_audio(self) -> None:
        for frame in self.playback_framer.flush():
            self.outgoing.push_frame(frame)

    def clear_playback(self) -> None:
        self.outgoing.clear_frames()
        self.playback_resampler = Pcm16Resampler(TTS_SAMPLE_RATE, OUTGOING_SAMPLE_RATE)
        self.playback_framer = PcmFramer(OUTGOING_FRAME_BYTES)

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
        for transceiver in self.peer.getTransceivers():
            if transceiver.kind == "audio":
                transceiver.sender.replaceTrack(self.outgoing)
                transceiver.direction = "sendrecv"
        await self.peer.setLocalDescription(await self.peer.createAnswer())

        return self.peer.localDescription

    async def close(self) -> None:
        for task in self.tasks:
            task.cancel()
        await self.peer.close()
