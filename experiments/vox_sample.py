"""Generate independent Mandarin/English voice-design takes on Apple Silicon."""
import os
from pathlib import Path

os.environ["HF_HUB_OFFLINE"] = "1"
import mlx.core as mx
from mlx_audio.tts.utils import load_model
import numpy as np
import soundfile as sf

ROOT = Path(__file__).resolve().parents[1]
TEXT = ("当我们说 AI 应该服从人类时，究竟在说谁？"
        "比如，Anthropic 为 Claude 写了一部宪章。可是，如果两个人的要求正好相反，它该听谁的？")
STYLE = "三十岁左右的成年女性，普通话自然清晰，声线中性偏女性，音区中低，沉稳理性，像播客主持人和朋友讨论问题，语调克制，语速适中。"
LOW = "一位四十岁的女中音，低音区，略微沙哑，有胸腔共鸣，中性偏女声。冷静、客观地分析问题，像深夜访谈的资深女记者，普通话，平稳、舒缓、有思考感。"


if __name__ == "__main__":
    out = ROOT / "output/voxcpm"
    out.mkdir(parents=True, exist_ok=True)
    model = load_model(str(ROOT / "models/VoxCPM2-8bit"))
    for seed in (12, 31, 58, 71, 84):
        if (out / f"take-{seed}.wav").exists():
            continue
        mx.random.seed(seed)
        parts = list(model.generate(text=TEXT, instruct=STYLE if seed < 70 else LOW, max_tokens=560))
        data = np.concatenate([np.asarray(p.audio).flatten() for p in parts])
        sr = parts[0].sample_rate
        sf.write(out / f"take-{seed}.wav", data, sr)
        print(seed, sr, len(data)/sr, flush=True)
