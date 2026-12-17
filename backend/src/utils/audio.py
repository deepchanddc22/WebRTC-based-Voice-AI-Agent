import numpy as np
import numpy.typing as npt
import soxr

OUTGOING_SAMPLE_RATE = 48000
OUTGOING_FRAME_BYTES = 1920


class Pcm16Resampler:
    def __init__(self, source_rate: int, target_rate: int, source_channels: int = 1) -> None:
        self.source_channels = source_channels
        self.stream = soxr.ResampleStream(source_rate, target_rate, 1, dtype="int16", quality="LQ")

    def process(self, pcm: bytes) -> bytes:
        samples = np.frombuffer(pcm, dtype=np.int16)
        if self.source_channels > 1:
            frames = samples.reshape(-1, self.source_channels)
            samples = frames.mean(axis=1).astype(np.int16)

        resampled: npt.NDArray[np.int16] = self.stream.resample_chunk(samples)

        return resampled.tobytes()


class PcmFramer:
    def __init__(self, frame_bytes: int) -> None:
        self.frame_bytes = frame_bytes
        self.pending = b""

    def push(self, pcm: bytes) -> list[bytes]:
        self.pending += pcm
        count = len(self.pending) // self.frame_bytes
        cut = count * self.frame_bytes
        frames = [self.pending[i : i + self.frame_bytes] for i in range(0, cut, self.frame_bytes)]
        self.pending = self.pending[cut:]

        return frames

    def flush(self) -> list[bytes]:
        if not self.pending:
            return []

        last = self.pending.ljust(self.frame_bytes, b"\x00")
        self.pending = b""

        return [last]
