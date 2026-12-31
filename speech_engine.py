import os
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor

import streamlit as st

from voice_check import Speaker, assess

VOICE = "Ming 3.0 · B 号"
ROOT = Path(__file__).resolve().parent
REFERENCE = ROOT / "assets/ming-b.wav"
MODEL_DIR = ROOT / "models/Ming-3.0-tts-0.5B-8bit"
REFERENCE_TEXT = "大家好，我是惊蛰。你有没有发现，AI 回答问题的时候，听起来总是特别自信？哪怕它刚刚编了一篇论文，连作者都是现编的。"
REFERENCE_ID = sha256(REFERENCE.read_bytes() + REFERENCE_TEXT.encode()).hexdigest()


# Streamlit reruns on new threads. MLX streams must stay on the loading thread.
_WORKER = ThreadPoolExecutor(max_workers=1, thread_name_prefix="ming")


@st.cache_resource(show_spinner="正在加载本地配音模型…")
def load_tts():
    return _WORKER.submit(_load_model).result()


def _load_model():
    # Keep inference offline even if a tokenizer file is missing.
    os.environ["HF_HUB_OFFLINE"] = "1"
    from mlx_audio.tts.utils import load_model

    if not (MODEL_DIR / "config.json").is_file():
        raise ValueError(f"缺少本地模型：{MODEL_DIR}")
    path = ROOT / "models/campplus.onnx"
    if not path.is_file():
        raise ValueError("缺少 models/campplus.onnx，请按 README 下载 Ming 声纹模型。")
    return load_model(str(MODEL_DIR)), Speaker(path, REFERENCE)


def synthesize(model, text: str) -> bytes:
    wav, passed = _WORKER.submit(_generate, model, text).result()
    if not passed:
        st.warning(f"「{text}」三次配音均未通过声纹检查，已选最相似版本，请试听。")
    return wav


def _generate(engine, text):
    import soundfile as sf

    model, speaker = engine
    best, highest = None, -1.1
    for _ in range(3):
        data = _sample(model, text, speaker.reference.vector)
        profile = speaker.measure(data, 24000)
        score, passed = assess(speaker.reference, profile)
        if passed:
            best = data
            break
        if score > highest:
            highest, best = score, data
    audio = BytesIO()
    sf.write(audio, best, 24000, format="WAV")
    return audio.getvalue(), passed


def _sample(model, text, vector):
    import numpy as np
    from scipy.signal import resample_poly

    chunks = []
    for result in model.generate(text=text, ref_audio=str(REFERENCE), ref_text=REFERENCE_TEXT,
                                 spk_emb=vector):
        if result.sample_rate != 44100:
            raise ValueError("Ming 3.0 采样率异常")
        chunks.append(np.asarray(result.audio).reshape(-1))
    if not chunks or not any(chunk.size for chunk in chunks):
        raise RuntimeError("模型没有返回音频，请重新试听。")
    # Keep the existing 24 kHz timeline and cache format.
    return resample_poly(np.concatenate(chunks), 80, 147)
