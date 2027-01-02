"""Single-user local script editor and video preview."""
from dataclasses import replace
from uuid import uuid4
from hashlib import sha256
from io import BytesIO
import soundfile as sf
from pathlib import Path
import subprocess
import json

from playwright.sync_api import Error as BrowserError
import streamlit as st

import charts
import publishing
import research
import writer
from authoring import review, spoken
from cards import prepare
from intro import ROOT, RATE, FPS, render, speech, staged, studio_svg, timeline
from script import CARD_FIELDS, ACTIONS, DEFAULT_SPEED, EMOTIONS, parse
from speech_engine import VOICE, load_tts
from syntax_help import syntax_help

WORK = ROOT / "output/studio"
MEDIA = WORK / "media"
DRAFT = WORK / "draft.txt"
REPORT = WORK / "research.json"
THEME = WORK / "theme.txt"
IMAGES = {"png", "jpg", "jpeg", "webp"}
CODE = {"py", "js", "ts", "sql", "json", "sh", "css", "html", "java", "cpp", "rs", "go"}
state = st.session_state


def edit_sentence(cue, index, tag=None, edit_key=None, reading_key=None):
    text = state.draft
    start = cue.reading_offset if cue.reading else cue.offset
    end = cue.offset + len(cue.text)
    if reading_key:
        reading = state[reading_key].strip()
        if any(c in reading for c in "[]\n\r"):
            state.notice = "读音只填写朗读文字，请勿添加标签。"
            return
        value = (f"[读音:{reading}]" if reading else "") + cue.text
        # Freeze the auto-split boundary so the override covers exactly this screen.
        if reading and text[end:].lstrip(" \t")[:1] not in ("", "[", "\r", "\n") and cue.text[-1] not in "。！？!?；;":
            value += "\n"
    elif tag is not None:
        value = tag + text[start:end]
    else:
        value = state[edit_key].strip()
        if not value:
            state.notice = "要删除整句，请直接修改上方口播稿。"
            return
        if cue.reading and value == cue.text:
            return
    updated = text[:start] + value + text[end:]
    try:
        parse(updated)
    except ValueError as exc:
        state.notice = str(exc)
        return
    state.draft = updated
    state.pending_index = index


def insert_terms(cue, value):
    if any(c in value for c in "[]\r\n"):
        state.notice = "术语中不能包含方括号或换行。"
        return
    header = f"[术语:{value}]\n"
    updated = header + state.draft
    try:
        sentences = [c for c in parse(updated) if c.text]
    except ValueError as exc:
        state.notice = str(exc)
        return
    state.draft = updated
    state.pending_index = max(i for i, c in enumerate(sentences)
                              if c.offset <= cue.offset + len(header))


def save_uploads():
    for upload in state.uploads:
        name = upload.name
        if (Path(name).name != name or any(ch in name for ch in "[]\n\r")
                or name.startswith(".") or Path(name).suffix[1:].lower() not in IMAGES | CODE):
            state.notice = "素材文件名或类型无效，请使用普通文件名。"
            continue
        path = MEDIA / name
        data = upload.getvalue()
        if path.exists() and path.read_bytes() != data:
            state.notice = f"已有同名素材 {name}，请改名后上传。"
            continue
        if not path.exists():
            with staged(path) as temp:
                temp.write_bytes(data)


def chart_controls(cue, index):
    st.caption("从 Excel、Numbers 复制两列，或粘贴 CSV。第一列是类别，第二列是数值，支持 2–6 行。")
    raw = st.text_area("粘贴表格", key="chart_table", height=120,
                       placeholder="月份\t访问量\n一月\t120\n二月\t180\n三月\t150")
    a, b, c = st.columns(3)
    header = a.selectbox("首行", ["自动识别", "表头", "数据"], filter_mode=None)
    title = b.text_input("图表标题", max_chars=14, placeholder="默认取第二列表头")
    unit = c.text_input("单位（选填）", max_chars=5, placeholder="次、万元、%")
    kind = st.radio("图表类型", charts.KINDS, horizontal=True)
    if not raw.strip():
        return
    try:
        value = charts.table(raw, title, unit, {"自动识别": None, "表头": True, "数据": False}[header])
    except ValueError as exc:
        st.warning(str(exc))
        return
    st.image(charts.svg(kind, value), width="stretch")
    st.caption(f"共 {len(value.split('|'))-2} 个数据点 · 插入后数据随口播稿保存")
    st.button("插入图表", on_click=edit_sentence, args=(cue, index, f"[{kind}:{value}]"))


def tag_controls(cue, index):
    left, middle, right = st.columns([1, 1.65, 1], vertical_alignment="bottom")
    kind = left.selectbox("标签类型", ["表情", "动作", "停顿", "语速", "关键词", "术语", "公式",
                                      *CARD_FIELDS, "图表", "推导", "图片", "代码", "清屏", "重置"], filter_mode=None)
    if kind == "图表":
        chart_controls(cue, index)
        return
    if kind == "推导":
        st.caption("每行一步，共 2–3 步 KaTeX。每步配一句，跟随口播揭示。句数不一致时按时长均分，讲完后用清屏结束。")
        steps = st.text_area("推导步骤", placeholder="2x+4=10\n2x=6\nx=3").strip().splitlines()
        value = "=>".join(step.strip() for step in steps)
        st.button("插入推导", on_click=edit_sentence, args=(cue, index, f"[推导:{value}]"),
                  disabled=not 2 <= len(steps) <= 3 or not all(step.strip() for step in steps))
        return
    with middle:
        if kind in ("表情", "动作"):
            value = st.selectbox("选择"+kind, EMOTIONS if kind == "表情" else ACTIONS, filter_mode=None)
        elif kind in ("停顿", "语速"):
            bounds = (0., 60., .5) if kind == "停顿" else (.5, 2., DEFAULT_SPEED)
            value = str(st.number_input("秒" if kind == "停顿" else "倍速", *bounds, step=.1))
        elif kind == "术语":
            value = st.text_input("本稿术语", placeholder="数学大一统|朗兰兹互反律").strip()
            st.caption("每项 2–14 字，全稿生效，不显示也不朗读。")
        elif kind in ("图片", "代码"):
            types = IMAGES if kind == "图片" else CODE
            names = sorted(p.name for p in MEDIA.iterdir() if p.suffix[1:].lower() in types)
            value = st.selectbox("本地素材", names, filter_mode=None, placeholder="请先上传素材")
        elif kind in CARD_FIELDS:
            required, specs = CARD_FIELDS[kind]
            parts = []
            for i, (label, limit) in enumerate(specs):
                suffix = "（选填）" if i >= required else ""
                parts.append(st.text_input(label + suffix, max_chars=limit,
                                           key=f"card_{kind}_{i}").strip())
            value = "|".join(parts).rstrip("|")
            if any(c in part for part in parts for c in "[]|"):
                st.warning("字段中请勿使用方括号或竖线。")
                value = ""
            elif not all(parts[:required]) or "||" in value:
                value = ""
        elif kind in ("清屏", "重置"):
            value = ""
            st.caption("移除当前卡片" if kind == "清屏" else "恢复自动状态并清屏")
        else:
            value = st.text_input(kind, placeholder=r"6 \div 2 = 3" if kind == "公式" else "关键词").strip()
    if kind == "术语":
        right.button("插入稿首", width="stretch", on_click=insert_terms,
                     args=(cue, value), disabled=not value)
        return
    tag = f"[{kind}:{value}]" if value else f"[{kind}]"
    right.button("插入句前", width="stretch", on_click=edit_sentence, args=(cue, index, tag),
                 disabled=not value and kind not in ("清屏", "重置"))


def stamp(path):
    try:
        info = Path(path).stat()
        return info.st_size, info.st_mtime_ns, info.st_ino
    except FileNotFoundError:
        return None


def draft_key(cues):
    files = {c.card.value for c in cues if c.card and c.card.kind in ("图片", "代码")}
    assets = [(name, stamp(MEDIA/name)) for name in sorted(files)
              if (MEDIA/name).resolve().is_relative_to(MEDIA.resolve())]
    return sha256((state.theme + state.draft + repr(assets) + repr([c.take for c in cues])).encode()).hexdigest()


def make_video(cues, single, identity):
    folder = WORK / ("sentence" if single else "full")
    slot = "last_sentence" if single else "export"
    cached = state.get(slot)
    if cached and cached[0] == identity and cached[4] == stamp(cached[2]):
        state.video = cached
        return
    cards = dict.fromkeys(c.card for c in cues if c.card)
    for card in cards:
        cards[card] = prepare(card, MEDIA)
    bar = st.progress(0, text="正在合成配音并同步字幕…")
    try:
        frames = list(timeline(cues, folder))
        render(folder, frames, cards, preview=single, theme=state.theme,
               progress=lambda v: bar.progress(v, text=f"正在渲染 · {v:.0%}"))
        path = str(folder / "jingzhe.mp4")
        state.video = (identity, single, path, len(frames), stamp(path))
        state[slot] = state.video
    finally:
        bar.empty()


def save_report(report, draft):
    report["draft_hash"] = sha256(draft.encode()).hexdigest()
    with staged(REPORT) as temp:
        temp.write_text(json.dumps(report, ensure_ascii=False, indent=2))


def research_summary(report, updated):
    st.caption(report["usage"])
    if updated:
        st.warning("口播稿已修改。下方核查只对应生成时的原句，请重新核对。")
    for notice in report["notices"]:
        st.warning(notice)
    checks = report["checks"]
    st.caption(" · ".join(f"{name} {sum(c['status'] == name for c in checks)}"
                          for name in ("支持", "冲突", "证据不足")))
    with st.expander("检查证据与原文"):
        st.caption("仅核查部分关键说法。引文已匹配网页正文，支持程度由模型判断，请核对上下文。")
        st.caption("网页正文最多取前 9,000 个字符。若已换稿，可移除本次核查和书目，不影响口播稿。")
        if st.button("移除本次核查与书目"):
            REPORT.unlink(missing_ok=True)
            state.report = None
            st.rerun()
        st.text("检索词 · " + " / ".join(report["queries"]))
        for check in checks:
            sid = check["source"]
            label = f" · 文献 {sid:02}" if sid else ""
            st.text(f"第 {check['line']} 句 · {check['status']}{label}　{check['text']}")
            st.text(check["note"])
            if sid:
                st.text(check["quote"])
        for page in report["pages"]:
            st.text(f'{page["id"]:02}　{page["title"]}')
            st.link_button(f'查看原文 {page["id"]:02}', page["url"])


def writer_panel():
    try:
        models = writer.providers()
    except ValueError as exc:
        st.warning(str(exc))
        return
    with st.container(border=True):
        if not models:
            st.info("复制 llm.example.json 为 llm.local.json，填写模型和密钥即可启用。")
            return
        mode_col, duration_col = st.columns([2, 1])
        mode = mode_col.radio("处理方式", ["改写并加标签", "只加标签"], horizontal=True)
        target = duration_col.selectbox("目标时长", [0, 30, 60, 90, 120, 180, 300],
            format_func=lambda n: f"{n} 秒" if n else "不限", filter_mode=None,
            disabled=mode == "只加标签")
        style_col, model_col = st.columns(2)
        style = style_col.selectbox("编稿风格", list(writer.STYLES), filter_mode=None,
                                    disabled=mode == "只加标签")
        index = model_col.selectbox("编稿模型", range(len(models)),
                                    format_func=lambda i: models[i].name, filter_mode=None)
        provider = models[index]
        enabled = research.available(provider) and mode == "改写并加标签"
        online = st.toggle("联网研究与事实核查", value=False, disabled=not enabled,
                           help="仅适用于 DeepSeek 官方接口的改写模式。") and enabled
        if online:
            st.caption("请求会发送材料、检索词和网页正文。最多 3 次模型调用、2 次搜索、3 次网页读取，分别计费。仅点击生成时执行。")
        with st.form("writer", enter_to_submit=False, border=False):
            source = st.text_area("原始材料", height=160, key="source_material",
                                  placeholder="例如：为什么人会拖延？用生活中的例子讲清楚。也可以直接粘贴文章或口播稿。")
            if not online:
                st.caption("自动提炼对比和列表，无需手写标签。需要引用或来源时，把原话和出处一起粘贴进来即可。")
            st.caption("将向所选模型发送原始材料和编稿提示词，可能产生 API 费用。生成成功后直接替换下方口播稿。")
            submitted = st.form_submit_button("生成口播稿", type="primary")
        if submitted:
            usage = research.Usage()
            status = st.empty()
            try:
                notices = []
                if online:
                    draft, report = research.generate(provider, source, target, style, usage, status.info)
                    report["revision"] = sha256(draft.encode()).hexdigest()
                    save_report(report, draft)
                else:
                    status.info("正在改写、断句并安排表情和停顿…")
                    draft = writer.generate(provider, source, mode, notices=notices, style=style,
                                            target=target if mode == "改写并加标签" else 0)
                    for cue in parse(draft):
                        if cue.card and cue.card.kind in ("图片", "代码"):
                            prepare(cue.card, MEDIA)
                    report = None
                    REPORT.unlink(missing_ok=True)
            except ValueError as exc:
                st.error(str(exc))
                if online:
                    st.caption(usage.summary())
                return provider
            finally:
                status.empty()
            state.report = report
            for notice in notices:
                st.warning(notice)
            state.draft = draft
            state.target = target if mode == "改写并加标签" else 0
            state.pop("pending_index", None)
            state.takes = {}
        return provider


def rewrite_panel(provider, sentences, index, edit_key):
    cue = sentences[index]
    with st.expander("AI 改写本句"):
        st.caption("向所选模型发送本句、前后各一句正文、人设和改写要求，可能产生 API 费用。")
        instruction = st.selectbox("改写方向", ["更口语", "更简短", "更严谨", "一本正经地搞笑"],
                                   filter_mode=None)
        identity = (edit_key, instruction, provider.name)
        if st.button("生成改写建议"):
            state.pop("suggestion", None)
            try:
                with st.spinner("正在改写本句…"):
                    state.suggestion = identity, writer.rewrite(provider, sentences, index, instruction)
            except ValueError as exc:
                st.warning(str(exc))
        if state.get("suggestion") and state.suggestion[0] == identity:
            st.text(state.suggestion[1])
            state.proposed = state.suggestion[1]
            st.button("采用这句", on_click=edit_sentence, args=(cue, index),
                      kwargs={"edit_key": "proposed"})


def voice_controls(cues, index):
    # Distinguish repeated lines while retaining takes across unrelated edits.
    counts = {}
    keys = {}
    for cue in cues:
        if cue.text:
            pair = (cue.text, cue.reading, cue.speed)
            counts[pair] = counts.get(pair, 0) + 1
            keys[cue.offset] = (*pair, counts[pair])
    takes = state.setdefault("takes", {})
    cue = [c for c in cues if c.text][index]
    key = keys[cue.offset]
    history = takes.get(key, [""])
    words = cue.reading or spoken(cue.text)
    if words != cue.text:
        st.caption(f"实际朗读 · {words}")
    a, b, c = st.columns(3)
    listen = a.button("试听本句", width="stretch")
    retry = b.button("重新配音", width="stretch")
    undo = c.button("恢复上一版", disabled=len(history) == 1, width="stretch")
    if retry:
        history = history + [uuid4().hex]
    elif undo:
        history = history[:-1]
    audio_key = (VOICE, words, cue.speed)
    if listen or retry or undo:
        with st.spinner("正在配音…"):
            wav = BytesIO()
            sf.write(wav, speech(replace(cue, take=history[-1])), RATE, format="WAV")
            takes[key] = history
            state.preview = (audio_key, wav.getvalue())
            state.preview_take = history[-1]
    if len(history) > 1:
        st.caption(f"本句配音第 {len(history)} 版 · 当前会话内用于预览和导出")
    if (state.get("preview") and state.preview[0] == audio_key
            and state.get("preview_take") == history[-1]):
        st.audio(state.preview[1], format="audio/wav")
    return [replace(c, take=takes[keys[c.offset]][-1])
            if c.text and keys[c.offset] in takes else c for c in cues]


def publishing_panel(provider, cues, theme):
    source = [(c.text, c.card.value if c.card and c.card.kind == "关键词" else "") for c in cues if c.text]
    if state.get("post_source") != source or "post_title" not in state:
        state.post_source = source
        state.post_title = publishing.default_title(cues)
        state.post_body = ""
        state.post_tags = ""
    st.divider()
    st.markdown("**封面与发布文案**")
    if provider:
        st.caption(f"发送口播正文、关键词卡片和人设提示词至 {provider.name}，可能产生 API 费用。成功后替换下方标题、简介和话题。")
        if st.button("AI 生成发布文案", width="stretch"):
            try:
                with st.spinner("正在生成标题、简介和话题…"):
                    state.post_title, state.post_body, state.post_tags = publishing.generate_post(provider, cues)
            except ValueError as exc:
                st.warning(str(exc))
    title = st.text_input("封面与发布标题", key="post_title", max_chars=publishing.TITLE_LIMIT).strip()
    if title:
        aspect = st.radio("封面比例", list(publishing.COVER_SIZES), horizontal=True, key="cover_aspect")
        svg = publishing.cover_svg(title, theme, aspect)
        width, height = publishing.COVER_SIZES[aspect]
        st.image(svg, width="stretch")
        st.download_button(f"下载封面 PNG · {width} × {height}", lambda: publishing.cover_png(svg),
                           f"jingzhe-cover-{width}x{height}.png", "image/png", on_click="ignore", width="stretch")
    else:
        st.caption("输入标题即可预览封面。")
    body = st.text_input("发布简介", key="post_body", max_chars=180).strip()
    tags = st.text_input("话题标签", key="post_tags", placeholder="#惊蛰 #知识分享").strip()
    if body or tags:
        st.caption("复制发布文案")
        st.code("\n\n".join(s for s in (title, body, tags) if s), language=None, wrap_lines=True)
    st.caption("修改正文或关键词会重置文案，请先复制。发布仍由你手动完成。")


def main():
    st.set_page_config(page_title="惊蛰工作室", layout="wide")
    MEDIA.mkdir(parents=True, exist_ok=True)
    if "draft" not in state:
        state.draft = (DRAFT if DRAFT.exists() else ROOT/"examples/zero_cards.txt").read_text()
    if "report" not in state:
        state.report = None
        if REPORT.exists():
            try:
                saved_report = json.loads(REPORT.read_text())
                if isinstance(saved_report, dict) and saved_report.get("draft_hash") == sha256(state.draft.encode()).hexdigest():
                    state.report = saved_report
            except (OSError, ValueError):
                st.warning("无法读取核查记录，仍可编辑口播稿。")
    st.title("惊蛰工作室")
    st.caption(f"{VOICE}  ·  默认 {DEFAULT_SPEED} 倍速  ·  中文口播　 /　9:16 竖屏　 /　草稿自动保存到本机")
    load_tts()
    editor, viewer = st.columns([1.7, 1], gap="large")
    with viewer:
        saved = THEME.read_text().strip() if THEME.exists() else "day"
        themes = {"day": "日间", "night": "夜间"}
        if "theme" not in state:
            state.theme = saved if saved in themes else "day"
        theme = st.radio("工作室主题", list(themes), format_func=themes.get,
                         key="theme", horizontal=True)
        if theme != saved:
            with staged(THEME) as temp:
                temp.write_text(theme)
    with editor:
        provider = writer_panel()
        # Outside the form, Streamlit applies edits on blur (Tab or click).
        st.html('<style>.st-key-draft [data-testid="InputInstructions"] {display:none}</style>')
        label, help_area = st.columns([1, 1], vertical_alignment="center")
        label.markdown("**口播稿**")
        with help_area.container(horizontal=True, horizontal_alignment="right"):
            syntax_help()
        st.text_area("口播稿", key="draft", height=216, label_visibility="collapsed",
                     placeholder="粘贴中文口播稿，按 Tab 或点击别处自动保存并分句")
        if not DRAFT.exists() or DRAFT.read_text() != state.draft:
            with staged(DRAFT) as temp:
                temp.write_text(state.draft)
            if state.report and state.report["draft_hash"] != sha256(state.draft.encode()).hexdigest():
                save_report(state.report, state.draft)
        if "notice" in state:
            st.warning(state.pop("notice"))
        try:
            cues = parse(state.draft)
        except ValueError as exc:
            st.info(str(exc))
            return
        sentences = [c for c in cues if c.text]
        seconds, warnings = review(cues, state.get("target", 0))
        st.caption(f"约 {seconds:.1f} 秒 · 按原速每秒 4 字估算，含语速调整和停顿，以成片为准")
        if warnings:
            with st.expander(f"稿件检查 · {len(warnings)} 条提示（不核验事实）"):
                for warning in warnings:
                    st.write(warning)
        # Remount both widgets when the draft changes, even for equal-length lists.
        # Only edits made through the sentence controls retain the selected row.
        revision = sha256(state.draft.encode()).hexdigest()
        report = state.report
        if report:
            research_summary(report, report["revision"] != revision)
        selection_key = f"selection_{revision}"
        if "pending_index" in state:
            state[selection_key] = min(state.pop("pending_index"), len(sentences) - 1)
        index = st.selectbox(
            f"选择句子 · 共 {len(sentences)} 句", range(len(sentences)),
            format_func=lambda i: f"{i+1:02}　{sentences[i].text}",
            key=selection_key, filter_mode=None,
        )
        cue = sentences[index]
        edit_key = f"edit_{revision}_{index}"
        st.text_input("单句修改 · 回车或移开焦点同步到原稿", value=cue.text, key=edit_key,
                      on_change=edit_sentence, args=(cue, index), kwargs={"edit_key": edit_key})
        tag_controls(cue, index)
        if report:
            with st.expander("插入研究来源"):
                for page in report["pages"]:
                    st.text(page["title"])
                    if cue.card and cue.card.kind == "来源" and cue.card.value == page["card"]:
                        st.caption("本句正在展示这张来源卡")
                        continue
                    st.button(f'插入文献 {page["id"]:02}', on_click=edit_sentence,
                              args=(cue, index, f'[来源:{page["card"]}]'))
        reading_key = f"reading_{revision}_{index}"
        st.text_input("本句配音 · 留空自动读，修改字幕后恢复自动",
                      value=cue.reading, placeholder=spoken(cue.text), max_chars=48,
                      key=reading_key, on_change=edit_sentence, args=(cue, index),
                      kwargs={"reading_key": reading_key})
        if provider:
            rewrite_panel(provider, sentences, index, edit_key)
        with st.expander("上传素材 · 图片与代码"):
            st.file_uploader("选择文件，上传后在标签类型中选择图片或代码",
                             type=sorted(IMAGES | CODE), accept_multiple_files=True,
                             key="uploads", on_change=save_uploads)
            st.caption("素材保存在本机，可重复使用。代码只展示，不执行。")
        cues = voice_controls(cues, index)
        cue = [c for c in cues if c.text][index]
        b, c = st.columns(2)
        single = b.button("预览本句", width="stretch")
        full = c.button("生成完整视频", type="primary", width="stretch")
        key = draft_key(cues)
        for slot in ("export", "video", "last_sentence"):
            cached = state.get(slot)
            if cached and cached[4] != stamp(cached[2]):
                del state[slot]
        if full or single:
            make_video([cue] if single else cues, single, (key, index if single else None))
    with viewer, st.container(width=324):
        video = state.get("video")
        if video and video[0] in ((key, index), (key, None)):
            st.caption(f"{'单句预览' if video[1] else '完整视频'} · {video[3]/FPS:.1f} 秒")
            st.video(video[2])
        else:
            st.caption("画面预览 · 选择左侧预览或生成视频")
            st.image(studio_svg(theme), width="stretch")
        if state.get("export") and state.export[0] == (key, None):
            if not video or video[1]:
                if st.button("查看完整视频", width="stretch"):
                    state.video = state.export
                    st.rerun()
            with open(state.export[2], "rb") as file:
                st.download_button("下载 MP4 · 1080 × 1920", file, "jingzhe.mp4",
                                   "video/mp4", width="stretch", on_click="ignore")
        publishing_panel(provider, cues, theme)
        if report:
            st.markdown("**完整研究资料 · 可复制**")
            if report["revision"] != revision:
                st.caption("以下资料来自修改前的稿件。")
            st.code(research.references(report["pages"]), language=None, wrap_lines=True)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, RuntimeError, ImportError, BrowserError, subprocess.SubprocessError) as error:
        st.error(f"生成失败，请检查素材、模型和 Chrome。{error}")
