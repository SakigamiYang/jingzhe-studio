"""Local speaker checks for Ming's fixed reference voice."""
from dataclasses import dataclass
from math import gcd
from pathlib import Path

import numpy as np
from scipy.signal import resample_poly


def pitch(samples: np.ndarray) -> float | None:
    """Median fundamental frequency in Hz over periodic 50 ms windows at 16 kHz."""
    if len(samples) < 800:
        return None
    frames = np.lib.stride_tricks.sliding_window_view(samples, 800)[::320]
    frames = frames - frames.mean(axis=1, keepdims=True)
    power = np.abs(np.fft.rfft(frames, n=1600)) ** 2
    corr = np.fft.irfft(power, axis=1)
    lag = 46 + corr[:, 46:201].argmax(axis=1)
    good = (corr[:, 0] > .08) & (corr[np.arange(len(lag)), lag] > .5 * corr[:, 0])
    if good.sum() < 5:
        return None
    return float(np.median(16000 / lag[good]))


@dataclass(frozen=True)
class Profile:
    vector: np.ndarray
    hz: float | None


class Speaker:
    def __init__(self, path: Path, reference: Path):
        import onnxruntime as ort
        import soundfile as sf
        ort.disable_telemetry_events()
        options = ort.SessionOptions()
        options.intra_op_num_threads = 2
        self.session = ort.InferenceSession(str(path), options, providers=["CPUExecutionProvider"])
        self.reference = self.measure(*sf.read(reference, dtype="float32"))

    def measure(self, audio: np.ndarray, rate: int) -> Profile:
        import kaldi_native_fbank as knf
        div = gcd(rate, 16000)
        audio = resample_poly(audio, 16000 // div, rate // div)
        opts = knf.FbankOptions()
        opts.mel_opts.num_bins = 80
        opts.frame_opts.dither = 0
        bank = knf.OnlineFbank(opts)
        bank.accept_waveform(16000, audio.tolist())
        if bank.num_frames_ready < 10:
            raise ValueError("配音过短，无法检查声纹")
        features = np.stack([bank.get_frame(i) for i in range(bank.num_frames_ready)])
        features -= features.mean(axis=0)
        vec = self.session.run(None, {self.session.get_inputs()[0].name: features[None]})[0][0]
        if vec.shape != (192,) or not np.isfinite(vec).all() or not np.linalg.norm(vec):
            raise ValueError("声纹特征无效")
        return Profile(vec, pitch(audio))


def similarity(a: Profile, b: Profile) -> float:
    return float(a.vector @ b.vector / (np.linalg.norm(a.vector) * np.linalg.norm(b.vector)))


def assess(reference: Profile, sample: Profile) -> tuple[float, bool]:
    """Use pitch only to corroborate a borderline speaker match."""
    score = similarity(reference, sample)
    ratio = sample.hz / reference.hz if sample.hz and reference.hz else 1.
    shifted = ratio < .72 or ratio > 1.45
    return score, score >= (.58 if shifted else .42)
