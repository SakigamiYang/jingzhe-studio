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


def main():
    st.title("惊蛰工作室")
    required = ("config.json", "model.safetensors", "speech_tokenizer/model.safetensors")
    if not all((MODEL_DIR / filename).is_file() for filename in required):
        st.error(f"模型文件不完整，请按 README 下载到 {MODEL_DIR}")
        st.stop()
    try:
        model, lock = load_tts()
        st.caption(f"本地配音 · Qwen3-TTS 1.7B · {VOICE}")
        text = st.text_area("口播稿", "大家好，我是惊蛰。").strip()
        if st.button("试听", disabled=not text):
            with st.spinner("正在生成配音…"), lock:
                st.session_state.preview = ((VOICE, text), synthesize(model, text))
        preview = st.session_state.get("preview")
        if preview and preview[0] == (VOICE, text):
            st.audio(preview[1], format="audio/wav")
    except (OSError, ValueError, RuntimeError, ImportError) as error:
        st.error(f"本地配音失败：{error}")


if __name__ == "__main__":
    main()
