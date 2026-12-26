import os
from io import BytesIO
from pathlib import Path
from threading import Lock

import streamlit as st

VOICE = "Serena"
STYLE = "用温暖自然的年轻女声，像和朋友聊天一样，语速适中，语气轻松平稳。"
MODEL_DIR = Path(__file__).resolve().parent / "models" / "Qwen3-TTS-12Hz-1.7B-CustomVoice-8bit"


@st.cache_resource(show_spinner="正在加载本地配音模型…")
def load_tts():
    # Keep inference offline even if a tokenizer file is missing.
    os.environ["HF_HUB_OFFLINE"] = "1"
    from mlx_audio.tts.utils import load_model

    return load_model(str(MODEL_DIR)), Lock()


def synthesize(model, text: str) -> bytes:
    import numpy as np
    import soundfile as sf

    audio = BytesIO()
    chunks = []
    for result in model.generate(text=text, voice=VOICE.lower(), lang_code="chinese",
                                 temperature=0.55, instruct=STYLE):
        chunks.append(np.asarray(result.audio).reshape(-1))
    if not chunks or not any(chunk.size for chunk in chunks):
        raise RuntimeError("模型没有返回音频，请重新试听。")
    sf.write(audio, np.concatenate(chunks), result.sample_rate, format="WAV")
    return audio.getvalue()


