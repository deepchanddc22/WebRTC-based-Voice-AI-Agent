import numpy as np

from src.utils.audio import OUTGOING_FRAME_BYTES, OUTGOING_SAMPLE_RATE, Pcm16Resampler, PcmFramer


def make_sine(rate: int, seconds: float, channels: int) -> bytes:
    times = np.arange(int(rate * seconds)) / rate
    wave = (np.sin(2 * np.pi * 440 * times) * 10000).astype(np.int16)

    return np.repeat(wave, channels).tobytes()


def test_stereo_48k_to_mono_16k() -> None:
    resampler = Pcm16Resampler(48000, 16000, source_channels=2)
    source = make_sine(48000, 1.0, channels=2)
    chunk = 960 * 2 * 2
    output = b"".join(
        resampler.process(source[i : i + chunk]) for i in range(0, len(source), chunk)
    )
    samples = np.frombuffer(output, dtype=np.int16)

    assert abs(len(samples) - 16000) < 200
    peak = np.fft.rfftfreq(len(samples), 1 / 16000)[np.abs(np.fft.rfft(samples)).argmax()]
    assert abs(peak - 440) < 5


def test_mono_24k_to_48k_doubles_length() -> None:
    resampler = Pcm16Resampler(24000, 48000)
    output = resampler.process(make_sine(24000, 1.0, channels=1))

    assert abs(len(output) // 2 - 48000) < 400


def test_framer_emits_only_full_frames_and_keeps_the_rest() -> None:
    framer = PcmFramer(4)

    assert framer.push(b"abc") == []
    assert framer.push(b"defghij") == [b"abcd", b"efgh"]
    assert framer.pending == b"ij"


def test_framer_flush_pads_the_last_frame_with_silence() -> None:
    framer = PcmFramer(4)
    framer.push(b"ab")

    assert framer.flush() == [b"ab\x00\x00"]
    assert framer.flush() == []


def test_outgoing_frame_is_20ms_of_48k_mono() -> None:
    assert OUTGOING_FRAME_BYTES == OUTGOING_SAMPLE_RATE * 20 // 1000 * 2


def test_aura_audio_becomes_20ms_frames_at_48k() -> None:
    resampler = Pcm16Resampler(24000, OUTGOING_SAMPLE_RATE)
    framer = PcmFramer(OUTGOING_FRAME_BYTES)
    source = make_sine(24000, 1.0, channels=1)
    frames: list[bytes] = []
    for i in range(0, len(source), 4800):
        frames += framer.push(resampler.process(source[i : i + 4800]))
    frames += framer.flush()

    assert {len(frame) for frame in frames} == {OUTGOING_FRAME_BYTES}
    samples = np.frombuffer(b"".join(frames), dtype=np.int16)
    peak = np.fft.rfftfreq(len(samples), 1 / 48000)[np.abs(np.fft.rfft(samples)).argmax()]
    assert abs(peak - 440) < 10
    assert abs(len(frames) - 50) <= 2
