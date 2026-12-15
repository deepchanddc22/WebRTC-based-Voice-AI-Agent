import time

import pytest
from aiortc.mediastreams import MediaStreamError

from src.service.outgoing_audio_track import SILENCE, OutgoingAudioTrack
from src.utils.audio import OUTGOING_FRAME_BYTES


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.mark.anyio
async def test_recv_returns_silence_when_queue_is_empty():
    track = OutgoingAudioTrack()
    frame = await track.recv()

    assert frame.sample_rate == 48000
    assert frame.samples == 960
    assert bytes(frame.planes[0])[:OUTGOING_FRAME_BYTES] == SILENCE


@pytest.mark.anyio
async def test_recv_returns_queued_frames_in_order_then_silence():
    track = OutgoingAudioTrack()
    first = b"\x01\x00" * 960
    second = b"\x02\x00" * 960
    track.push_frame(first)
    track.push_frame(second)

    frames = [bytes((await track.recv()).planes[0])[:OUTGOING_FRAME_BYTES] for _ in range(3)]

    assert frames == [first, second, SILENCE]
    assert track.queued_frames == 0


@pytest.mark.anyio
async def test_recv_advances_timestamps_and_paces_at_20ms():
    track = OutgoingAudioTrack()
    start = time.monotonic()
    frames = [await track.recv() for _ in range(6)]
    elapsed = time.monotonic() - start

    assert [frame.pts for frame in frames] == [0, 960, 1920, 2880, 3840, 4800]
    assert 0.08 <= elapsed < 0.2


def test_push_frame_rejects_wrong_size():
    track = OutgoingAudioTrack()

    with pytest.raises(ValueError):
        track.push_frame(b"\x00" * 10)


@pytest.mark.anyio
async def test_recv_raises_after_stop():
    track = OutgoingAudioTrack()
    track.stop()

    with pytest.raises(MediaStreamError):
        await track.recv()
