import numpy as np
import numpy.typing as npt
import soxr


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
