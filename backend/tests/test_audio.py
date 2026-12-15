import numpy as np

from src.utils.audio import Pcm16Resampler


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
