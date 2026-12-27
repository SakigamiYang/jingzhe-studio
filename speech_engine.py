import os
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor

import streamlit as st

VOICE = "VoxCPM2 · B 31号"
ROOT = Path(__file__).resolve().parent
REFERENCE = ROOT / "assets/voice-31.wav"
MODEL_DIR = ROOT / "models/VoxCPM2-8bit"
REFERENCE_ID = sha256(REFERENCE.read_bytes()).hexdigest()


# Streamlit reruns on new threads. MLX streams must stay on the loading thread.
_WORKER = ThreadPoolExecutor(max_workers=1, thread_name_prefix="vox")


@st.cache_resource(show_spinner="正在加载本地配音模型…")
def load_tts():
    return _WORKER.submit(_load_model).result()


def _load_model():
    # Keep inference offline even if a tokenizer file is missing.
    os.environ["HF_HUB_OFFLINE"] = "1"
    from mlx_audio.tts.utils import load_model

    if not (MODEL_DIR / "config.json").is_file():
        raise ValueError(f"缺少本地模型：{MODEL_DIR}")
    return load_model(str(MODEL_DIR))


def synthesize(model, text: str) -> bytes:
    return _WORKER.submit(_generate, model, text).result()


def _generate(model, text):
    import numpy as np
    import soundfile as sf

    from scipy.signal import resample_poly

    audio = BytesIO()
    chunks = []
    for result in model.generate(text=text, ref_audio=str(REFERENCE), max_tokens=300):
        if result.sample_rate != 48000:
            raise ValueError("VoxCPM2 采样率异常")
        chunks.append(np.asarray(result.audio).reshape(-1))
    if not chunks or not any(chunk.size for chunk in chunks):
        raise RuntimeError("模型没有返回音频，请重新试听。")
    # Keep the existing 24 kHz timeline and cache format.
    sf.write(audio, resample_poly(np.concatenate(chunks), 1, 2), 24000, format="WAV")
    return audio.getvalue()
