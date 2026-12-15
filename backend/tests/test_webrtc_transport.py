import asyncio
import fractions

import av
import numpy as np
import pytest
from aiortc import MediaStreamTrack, RTCPeerConnection

from src.model.voice_event import StateEvent
from src.service.webrtc_transport import WebRtcTransport


class SineTrack(MediaStreamTrack):
    kind = "audio"

    def __init__(self) -> None:
        super().__init__()
        self.position = 0

    async def recv(self) -> av.AudioFrame:
        await asyncio.sleep(0.02)
        times = (np.arange(960) + self.position) / 48000
        wave = (np.sin(2 * np.pi * 440 * times) * 10000).astype(np.int16)
        frame = av.AudioFrame.from_ndarray(wave.reshape(1, -1), format="s16", layout="mono")
        frame.sample_rate = 48000
        frame.pts = self.position
        frame.time_base = fractions.Fraction(1, 48000)
        self.position += 960

        return frame


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


async def connect_client(transport: WebRtcTransport, client: RTCPeerConnection) -> None:
    await client.setLocalDescription(await client.createOffer())
    answer = await transport.accept_offer(client.localDescription.sdp, client.localDescription.type)
    await client.setRemoteDescription(answer)


@pytest.mark.anyio
async def test_accept_offer_returns_answer() -> None:
    async def ignore_audio(pcm: bytes) -> None:
        return None

    client = RTCPeerConnection()
    client.addTransceiver("audio", direction="sendrecv")
    client.createDataChannel("events")
    await client.setLocalDescription(await client.createOffer())
    transport = WebRtcTransport(ignore_audio)

    answer = await transport.accept_offer(client.localDescription.sdp, client.localDescription.type)

    assert answer.type == "answer"
    assert "m=audio" in answer.sdp
    assert "m=application" in answer.sdp
    await transport.close()
    await client.close()


@pytest.mark.anyio
async def test_mic_audio_arrives_as_16k_mono() -> None:
    chunks: list[bytes] = []
    received = asyncio.Event()

    async def collect_audio(pcm: bytes) -> None:
        chunks.append(pcm)
        if len(b"".join(chunks)) >= 6400:
            received.set()

    client = RTCPeerConnection()
    client.addTrack(SineTrack())
    transport = WebRtcTransport(collect_audio)
    await connect_client(transport, client)

    await asyncio.wait_for(received.wait(), timeout=10)
    await transport.close()
    await client.close()

    samples = np.frombuffer(b"".join(chunks), dtype=np.int16)
    peak = np.fft.rfftfreq(len(samples), 1 / 16000)[np.abs(np.fft.rfft(samples)).argmax()]
    assert abs(peak - 440) < 10


async def ignore_audio(pcm: bytes) -> None:
    return None


@pytest.mark.anyio
async def test_send_event_reaches_browser_data_channel() -> None:
    messages: asyncio.Queue[str] = asyncio.Queue()
    transport = WebRtcTransport(ignore_audio)
    client = RTCPeerConnection()
    channel = client.createDataChannel("events")
    channel.on("message", messages.put_nowait)
    channel_ready = asyncio.Event()
    transport.peer.on("datachannel", lambda _: channel_ready.set())
    await connect_client(transport, client)

    await asyncio.wait_for(channel_ready.wait(), timeout=10)
    transport.send_event(StateEvent(state="listening"))

    assert (
        await asyncio.wait_for(messages.get(), timeout=10) == '{"type":"state","state":"listening"}'
    )
    await transport.close()
    await client.close()


def test_send_event_without_channel_fails() -> None:
    transport = WebRtcTransport(ignore_audio)

    with pytest.raises(RuntimeError, match="not open"):
        transport.send_event(StateEvent(state="listening"))


@pytest.mark.anyio
async def test_send_audio_queues_20ms_frames_and_clear_playback_empties_them():
    transport = WebRtcTransport(lambda pcm: asyncio.sleep(0))
    transport.send_audio(b"\x00\x00" * 2400)

    assert transport.outgoing.queued_frames == 4

    transport.send_audio(b"\x00\x00" * 100)
    transport.finish_audio()

    assert transport.outgoing.queued_frames == 5

    transport.clear_playback()

    assert transport.outgoing.queued_frames == 0
    assert transport.playback_framer.pending == b""
    await transport.close()
