# Jingzhe Studio

Local Mandarin animation studio for Apple Silicon Macs. Requires uv, Metal, Google Chrome and npm.

See the [version plan](ROADMAP.md).

## License

Jingzhe Studio is source-available under the [MIT + No Capture License (MITNC-1.1)](LICENSE).
It is not OSI-approved open source. Third-party dependencies and model weights
remain subject to their own licenses.

## GPT prompt

[惊蛰口播稿 · 中文提示词](prompts/惊蛰口播稿.md) — Copy the entire file into GPT, fill in the last section, and paste the resulting script into Streamlit without the code fences.

## First setup

Install locked dependencies in the project virtual environment and download
the Ming 3.0 TTS weights into the project.

```sh
uv sync --locked
npm ci --ignore-scripts
.venv/bin/hf download mlx-community/Ming-3.0-tts-0.5B-8bit --local-dir models/Ming-3.0-tts-0.5B-8bit
.venv/bin/hf download inclusionAI/Ming-3.0-tts-0.5B campplus.onnx --local-dir models
```

## Run

Open Jingzhe Studio from Applications or Spotlight on the configured Mac.
The launcher uses the virtual environment in `~/playground/jingzhe-studio`.
The editor runs in a native WKWebView window. Close it with the red button,
⌘W or ⌘Q to stop the local service. Minimize to keep working in the background.
See [macOS build instructions](macos/README.md) to rebuild the app.

To run directly from a checkout without the macOS launcher:

```sh
.venv/bin/python -m streamlit run app.py
```

Opening the first Streamlit session loads the local model. Subsequent interactions
reuse it in the same process. Paste a script into 口播稿. Select a sentence,
edit it and press Enter. Use 插入句前 to insert tags before that sentence.
Upload images and code in 上传素材 before selecting the corresponding tag.
Select 试听本句 for audio, 预览本句 for a 540 × 960 clip or 生成完整视频
for the final 1080 × 1920 preview. 下载 MP4 downloads that same file.

Use one local editor at a time. The current draft, uploaded assets, and latest
sentence and full renders are stored under output/studio. Uploads persist after
removing them from the uploader. Use a new filename to replace an asset.
Save the full video before rendering another one. Restart Streamlit after
changing application code (file watching is disabled).
The default is Ming 3.0 TTS with assets/ming-b.wav as the fixed voice reference. No LM Studio or separate API server is required.

## Cover and TikTok copy

Under the preview, edit the suggested title (up to 24 characters). The cover
follows the current theme. Choose 封面比例 for 3:4 (1440 × 1920) or 4:3
(1920 × 1440). Both covers extend the room around
the centered character. 下载封面 PNG renders the selected image locally in
Chrome. MP4 output stays at 1080 × 1920. No model or image service is needed
for the cover.

AI 生成发布文案 sends caption text, keyword card text and character guidance to the selected drafting provider in
one request. Hashtags prioritize the main topic, named entities and takeaway.
It replaces the title, description and hashtags on success.
You can also fill them in manually. Copy the combined text from the code
block before changing the script or closing the session. Changes to speech
text or keywords reset the publishing fields. Publishing is manual.

## Studio theme

Choose 日间 or 夜间 above the preview. Day is the initial default.
The local choice persists in `output/studio/theme.txt`. Switching scenes
preserves the script and voice takes. Render again to export the new theme.
Both scenes share a fixed camera and subtle time-based eye, head and ear
movements. Explicit action tags take priority over automatic gestures.

For a night render from the command line, run
`uv run --locked python intro.py examples/night.txt --theme night`.
The CLI defaults to day and writes to the script's usual output directory.

## Optional AI drafting

Copy llm.example.json to llm.local.json if missing. The local file is ignored
by Git. Keep it private. Each entry supplies a label, API base URL (including
any version prefix), exact model ID and API key. The first entry is the default.
Both DeepSeek profiles use deepseek-flash. Set the same API key in both entries.
Quick mode disables thinking by default. Deep mode enables thinking with high effort. HTTPS is required except
on loopback. Reload the page after editing. Model availability and billing
depend on the account.

Paste source material into 原始材料 and click 生成口播稿. Only this button
sends the source and prompt to the selected service. A successful result
replaces the editable script and is saved locally without confirmation.
Failures leave the draft intact. Video generation remains manual.

The target duration applies to rewriting only. Runtime estimates assume four
characters per second and include pauses and speed changes. Local checks flag
repetitions, unresolved text and timing deviations. Verify facts manually.
Choose 编稿风格 for full rewrites. The selected style is independent of the model.
Edit [the character profile](prompts/惊蛰人设.md) to change the voice of full
rewrites, sentence rewrites and publishing copy. Those requests include the
profile text, so keep private details out. Tag-only mode skips the profile
and style. No automatic learning or extra API request is involved.

Select a sentence and fill in 本句配音 with the complete spoken line, up to 48
characters. Clear it to restore automatic speech. The equivalent syntax is
`[读音:惊蛰 Studio]Jingzhe Studio`. Place it last among tags, immediately
before one caption of at most 14 full-width glyphs in width on the same line. It applies once.
Changing the caption in the single-line editor clears the override. When
editing the raw script, update both together. Percentages, comma-grouped numbers (up to 12 integer digits), four-digit years
and Jingzhe have automatic spoken forms when no override is given.
The splitter favors keeping dates, times and quantities together when they fit
on one screen. Review ambiguous numeric strings and specify 本句配音 for IDs
or special notation.
See [pronunciation examples](examples/pronunciation.txt).

AI 改写本句 sends the character profile, the selected line, one neighboring line on each side and
the rewrite instructions to the selected service on request. Click 采用这句
to apply a suggestion. Existing tags stay in place.

重新配音 creates a fresh take for the selected occurrence. 恢复上一版 steps
back through takes. Preview and export use the active take. Selections last
for the Streamlit session and reset on successful full AI drafting. Identical
lines at the same speed are tracked by occurrence, so check them after reordering.

## Optional research

Select an official DeepSeek profile and 改写并加标签. Enable 联网研究与事实核查
before clicking 生成口播稿. The toggle is off by default. Each run uses up to
three chat calls (query planning, drafting and claim review), two
[Search](https://api-docs.deepseek.com/guides/search/) calls and three
[Fetch](https://api-docs.deepseek.com/guides/fetch/) calls. These can incur
separate charges. The selected key is used only with the official API.
Input, search queries and retrieved passages are sent to DeepSeek.

The app requests English results and reads up to 9,000 characters per page.
It only displays a supported or conflicting finding if the evidence excerpt
matches the retrieved text. This is a partial model review, not proof.
Check the cited passage, author, date and context before publishing.

Research-only source IDs expand to short source cards. Use 插入研究来源
to place a card manually. Copy the full list under 完整研究资料. It includes
all retrieved pages used for research, including those without a card.
The current report in `output/studio/research.json` contains queries, source
metadata, evidence and request counts. Edits mark the report stale. Another
successful generation replaces or clears it. Remove it under 检查证据与原文.

## Speaker consistency

Ming uses the B recording, transcript and a 192-dimensional speaker vector.
The MLX checkpoint contains CAMPPlus tensors without the inference graph.
The matching upstream ONNX file runs locally on CPU. Existing installations
should run the dependency sync and CAMPPlus download above once.
New clips use a separate cache key. A weak cosine match triggers a retry.
A large pitch change only affects borderline matches. After three rejected
takes the most similar one is kept with a warning during generation.
This check estimates voice consistency, not gender or transcription accuracy.

## Verify

```sh
uv run --locked python smoke_test.py
```

This verifies local model loading and cached or newly synthesized audio with Streamlit AppTest and checks that the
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
uv run --locked python intro.py examples/zero.txt
uv run --locked python intro.py examples/zero.txt --audio-only
uv run --locked python -m unittest
uv run --locked python card_smoke_test.py
```

Without a path the renderer uses examples/intro.txt. The CLI writes voice.wav, timeline.json and jingzhe.mp4
under output/renders/<script-stem> and replaces them on subsequent renders.
Audio-only runs leave any previous video untouched. Speech is cached in
output/speech by voice, model name, reference audio digest, text, speed and generation profile.
Clear that cache if replacing model weights under the same name.

Write UTF-8 text. Newlines and Chinese sentence endings split phrases.
Each phrase gets automatic expressions and occasional gestures. Optional tags:

- [表情:认真] persists until changed. Choices: 默认 微笑 开心 认真 疑惑 惊讶 思考 无语 无奈 生气 得意 坏笑.
- [动作:点头] applies to the next phrase only. Choices: 点头 摇头 歪头 挥手 摊手 指向上方 看向上方 抖耳朵.
- [停顿:0.6] inserts 0–60 seconds of silence instead of the usual inter-phrase gap.
- [语速:1.2] sets absolute playback tempo (0.5–2) until changed. The default is 0.9. Use [语速:1] for native speed.
- [重置] restores automatic behavior and the default 0.9× speed.

Place tags before the affected text. Each screen contains one line up to 770 px wide (14 full-width glyphs).
ASCII widths use rounded Chrome measurements for the SVG font, so mixed
English and Chinese can fit more characters. Recalibrate the table in
subtitles.py if the subtitle font changes.
Long phrases are split before TTS, preferring punctuation. Every continuation
retains the original expression, speed and card, but does not replay the gesture.
Each clip has its own measured duration. Use manual line breaks to improve
phrasing for unusual names or long English terms. The timing file uses seconds.

### Draft-specific terminology

The editor scans the entire current script for keywords, list entries,
comparison headings, source names and short Chinese quotations before
splitting. Add `[术语:数学大一统|Lean paranoid]` on a separate line to
protect additional expressions of 2–14 characters. The same drafting request
can supply this optional tag. The tag is silent and has no visual effect.

Matching is local, exact and case-sensitive. The in-memory set is discarded
after parsing. No external tokenizer, dictionary file or extra API call is
needed. Explicit line breaks, inline tags and the caption length limit
take precedence. Long-lived cards and long scripts without gestures get
advisory checks only.

## Knowledge cards

For formulas, install the pinned local KaTeX package once with Node.js and npm:

```sh
npm ci --ignore-scripts
uv run --locked python intro.py examples/zero_cards.txt
```

The renderer uses local fonts and assets. Put a tag before the phrase or
pause where a card should appear. One card stays visible until replaced,
cleared with `[清屏]`, or reset with `[重置]`. Tags are never spoken.

| Tag | Content |
| --- | --- |
| `[对比:缓存\|读取已有结果\|重配\|生成新声音]` | Two title/description pairs (8/16 characters each) |
| `[列表:编稿\|试听\|导出]` | 2–4 items of up to 16 characters each |
| `[引用:原文\|署名]` | Verbatim excerpt (48 characters), optional attribution (18) |
| `[来源:资料名称\|机构或日期]` | Title (32 characters), optional metadata (24) |
| `[关键词:条件概率]` | Short single-line heading |
| `[公式:P(A\mid B)=\frac{P(A\cap B)}{P(B)}]` | KaTeX math without dollar signs |
| `[图片:figures/plot.png]` | PNG, JPEG or WebP, aspect ratio preserved |
| `[代码:demo.py]` | UTF-8 snippet, 1–9 lines, highlighted by filename |

File paths must resolve inside the script directory. Code is displayed,
never executed. Split oversized cards into shorter examples. Formula tags
support one level of nested square brackets (e.g. `\sqrt[3]{8}`).

## Recovery and performance

Within a Streamlit session, the latest full render and latest sentence preview
are reused when the draft, referenced asset metadata, selection (for a single
sentence), and output file metadata still match. Refreshing the browser starts
a new session. The per-sentence WAV cache persists across sessions. Truncated,
unreadable or silent cached WAVs are regenerated on demand.

Drafts, uploads, speech clips and render outputs are written to temporary files
in the destination directory before replacement. A failed encode preserves the
last successful MP4. Audio and timeline files are published separately and can
describe a newer attempt. Keep enough free space for both the old and new film.
Audio analysis uses blocks of 256 frames; only the envelope and animation
instructions scale with duration during timeline assembly.

See [card examples](examples/knowledge.txt). Separate fields with ASCII pipes.
Ordinary AI drafting checks each quotation and source field for exact inclusion in the
input. Check attribution and factual accuracy yourself. Manual cards are
validated for structure and length only.

Paste a topic or plain prose without card markup. The model can infer comparisons
and lists. Include verbatim excerpts and bibliographic details in the input if
needed. External sources are fetched only in research mode. Common separator errors are normalized.
Malformed structured cards and unmatched citations are skipped with a warning
in the editor. Check spoken claims separately.

## Charts and step-by-step math

Select a sentence and choose 图表 under 标签类型. Paste two columns from
Excel or Numbers, or comma-separated CSV. Check the detected header and
row count, choose 柱状图 or 折线图, and click 插入图表. The script embeds
the data, so no spreadsheet is needed during rendering.

Use 2–6 unique labels (up to 6 characters each) and one numeric series.
Use consistent units. Percentages are displayed as entered, without scaling.
The horizontal axis follows input order at equal spacing. Both chart types
include zero in the vertical range. Example tags are in [charts.txt](examples/charts.txt).

Choose 推导 and enter 2–3 short KaTeX expressions, one per line.
`[推导:2x+4=10=>2x=6=>x=3]` reveals successive equations while retaining
previous steps. Use one spoken sentence per step, followed by `[清屏]` or a
different card. Automatic subtitle continuations and pauses do not advance
the step. If sentence and step counts differ, the steps use equal time slots.
The renderer displays the supplied math without checking its correctness.


## Animated cards

[Example script](examples/dynamic.txt) uses [average.py](examples/average.py)
as a display-only asset. Upload that file first in Streamlit or run
`uv run --locked python intro.py examples/dynamic.txt` from the repository root.

Use one spoken sentence per list item, comparison column or chart value.
The card stays in place until the next card or `[清屏]`. Pauses and automatic
subtitle continuations do not advance it. If counts differ, the card unfolds
quickly. Single-sentence preview uses only the selected audio, so check the
full video for multi-sentence timing.

Code cards highlight nonblank lines when two or more match the sentence
count. Simple equations emphasize the right-hand side of the final top-level
equals sign, timed to sentence two when there are two sentences. Derivation
cards retain their existing timing. All motion is automatic.
