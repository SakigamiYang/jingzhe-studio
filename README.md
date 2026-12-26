# Jingzhe Studio

Local Mandarin voice preview for Apple Silicon Macs. Requires uv and Metal access.

## First setup

Install locked dependencies in the project virtual environment and download
the CustomVoice weights and speech tokenizer into the project.

```sh
uv sync --locked
.venv/bin/hf download mlx-community/Qwen3-TTS-12Hz-1.7B-CustomVoice-8bit --revision 41d3337e8b7f2843a75841595fc14e4b9a7a4b96 --local-dir models/Qwen3-TTS-12Hz-1.7B-CustomVoice-8bit
```

## Run

```sh
uv run --locked streamlit run app.py --server.address localhost
```

Opening the first Streamlit session loads the local model. Subsequent interactions
reuse it in the same process. Enter a short Mandarin sentence and click 试听.
The default voice is Serena. No LM Studio or separate API server is required.

## Verify

```sh
uv run --locked python smoke_test.py
```

This runs actual local inference with Streamlit AppTest and checks that the
model loads only once and the resulting WAV contains a non-silent signal.

## Static artwork

Open [assets/studio.svg](assets/studio.svg) directly to view the 1080 × 1920 scene.
The SVG uses PingFang SC for the nameplate. Layers are ordered back to front:
`studio`, `jingzhe`, `desk`, `paws`, `microphone`, `coffee`. The paws sit above
the desk, so include both `jingzhe` and `paws` when isolating the character.
Keep the shared gradient definitions in `defs` when reusing layers.

## Render a script

Install Google Chrome and run from the project root:

```sh
uv run --group benchmark python intro.py examples/zero.txt
uv run --group benchmark python intro.py examples/zero.txt --audio-only
uv run --group benchmark python -m unittest
```

Without a path the renderer uses examples/intro.txt. Streamlit still provides
plain speech previews. The CLI writes voice.wav, timeline.json and jingzhe.mp4
under output/renders/<script-stem> and replaces them on subsequent renders.
Audio-only runs leave any previous video untouched. Speech is cached in
output/speech by voice, model name, style, text, speed and generation profile.
Clear that cache if replacing model weights under the same name.

Write UTF-8 text. Newlines and Chinese sentence endings split phrases.
Each phrase gets automatic expressions and occasional gestures. Optional tags:

- [表情:认真] persists until changed. Choices: 默认 微笑 开心 认真 疑惑 惊讶 思考 无语 无奈 生气 得意 坏笑.
- [动作:点头] applies to the next phrase only. Choices: 点头 摇头 歪头 挥手 摊手 指向上方 看向上方 抖耳朵.
- [停顿:0.6] inserts 0–60 seconds of silence instead of the usual inter-phrase gap.
- [语速:1.2] sets playback tempo (0.5–2) until changed.
- [重置] restores automatic behavior and normal speed.

Place tags before the affected text. Long subtitles are paged proportionally
within each clip. The timing file uses seconds.

## Knowledge cards

For formulas, install the pinned local KaTeX package once with Node.js and npm:

```sh
npm ci --ignore-scripts
uv run --group benchmark python intro.py examples/zero_cards.txt
```

The renderer uses local fonts and assets. Put a tag before the phrase or
pause where a card should appear. One card stays visible until replaced,
cleared with `[清屏]`, or reset with `[重置]`. Tags are never spoken.

| Tag | Content |
| --- | --- |
| `[关键词:条件概率]` | Short single-line heading |
| `[公式:P(A\mid B)=\frac{P(A\cap B)}{P(B)}]` | KaTeX math without dollar signs |
| `[图片:figures/plot.png]` | PNG, JPEG or WebP, aspect ratio preserved |
| `[代码:demo.py]` | UTF-8 snippet, 1–9 lines, highlighted by filename |

File paths must resolve inside the script directory. Code is displayed,
never executed. Split oversized cards into shorter examples. Formula tags
support one level of nested square brackets (e.g. `\sqrt[3]{8}`).
