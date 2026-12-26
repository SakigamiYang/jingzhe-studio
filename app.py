"""Single-user local script editor and video preview."""
from hashlib import sha256
from io import BytesIO
import soundfile as sf
from pathlib import Path
import subprocess

from playwright.sync_api import Error as BrowserError
import streamlit as st

from cards import prepare
from intro import ROOT, RATE, FPS, render, speech, staged, timeline
from script import ACTIONS, EMOTIONS, parse
from speech_engine import VOICE, load_tts

WORK = ROOT / "output/studio"
MEDIA = WORK / "media"
DRAFT = WORK / "draft.txt"
IMAGES = {"png", "jpg", "jpeg", "webp"}
CODE = {"py", "js", "ts", "sql", "json", "sh", "css", "html", "java", "cpp", "rs", "go"}
state = st.session_state


def edit_sentence(cue, tag=None):
    text = state.draft
    value = state.edit.strip() if tag is None else tag + cue.text
    if not value:
        state.notice = "要删除整句，请直接修改上方口播稿。"
        return
    updated = text[:cue.offset] + value + text[cue.offset+len(cue.text):]
    try:
        parse(updated)
    except ValueError as exc:
        state.notice = str(exc)
        return
    state.draft = updated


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


def tag_controls(cue):
    left, middle, right = st.columns([1, 1.65, 1], vertical_alignment="bottom")
    kind = left.selectbox("标签类型", ["表情", "动作", "停顿", "语速", "关键词", "公式",
                                      "图片", "代码", "清屏", "重置"], filter_mode=None)
    with middle:
        if kind in ("表情", "动作"):
            value = st.selectbox("选择"+kind, EMOTIONS if kind == "表情" else ACTIONS, filter_mode=None)
        elif kind in ("停顿", "语速"):
            bounds = (0., 60., .5) if kind == "停顿" else (.5, 2., 1.)
            value = str(st.number_input("秒" if kind == "停顿" else "倍速", *bounds, step=.1))
        elif kind in ("图片", "代码"):
            types = IMAGES if kind == "图片" else CODE
            names = sorted(p.name for p in MEDIA.iterdir() if p.suffix[1:].lower() in types)
            value = st.selectbox("本地素材", names, filter_mode=None, placeholder="请先上传素材")
        elif kind in ("清屏", "重置"):
            value = ""
            st.caption("移除当前卡片" if kind == "清屏" else "恢复自动状态并清屏")
        else:
            value = st.text_input(kind, placeholder=r"6 \div 2 = 3" if kind == "公式" else "关键词").strip()
    tag = f"[{kind}:{value}]" if value else f"[{kind}]"
    right.button("插入句前", width="stretch", on_click=edit_sentence, args=(cue, tag),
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
    return sha256((state.draft + repr(assets)).encode()).hexdigest()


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
        render(folder, frames, cards, preview=single,
               progress=lambda v: bar.progress(v, text=f"正在渲染 · {v:.0%}"))
        path = str(folder / "jingzhe.mp4")
        state.video = (identity, single, path, len(frames), stamp(path))
        state[slot] = state.video
    finally:
        bar.empty()


def main():
    st.set_page_config(page_title="惊蛰工作室", layout="wide")
    MEDIA.mkdir(parents=True, exist_ok=True)
    if "draft" not in state:
        state.draft = (DRAFT if DRAFT.exists() else ROOT/"examples/zero_cards.txt").read_text()
    st.title("惊蛰工作室")
    st.caption(f"{VOICE}  ·  中文口播　 /　9:16 竖屏　 /　草稿自动保存到本机")
    load_tts()
    editor, viewer = st.columns([1.7, 1], gap="large")
    with editor:
        st.text_area("口播稿", key="draft", height=216, placeholder="粘贴中文口播稿，换行可分句")
        if not DRAFT.exists() or DRAFT.read_text() != state.draft:
            with staged(DRAFT) as temp:
                temp.write_text(state.draft)
        if "notice" in state:
            st.warning(state.pop("notice"))
        try:
            cues = parse(state.draft)
        except ValueError as exc:
            st.info(str(exc))
            return
        sentences = [c for c in cues if c.text]
        # Streamlit may return the old formatted label when the options change.
        selected = state.get("selection", 0)
        if isinstance(selected, str):
            number, separator, _ = selected.partition("　")
            selected = int(number) - 1 if separator and number.isdecimal() else 0
        if not isinstance(selected, int) or not 0 <= selected < len(sentences):
            selected = 0
        if state.get("selection", 0) != selected:
            state.selection = selected
        index = st.selectbox(f"选择句子 · 共 {len(sentences)} 句", range(len(sentences)),
                             format_func=lambda i: f"{i+1:02}　{sentences[i].text}", key="selection", filter_mode=None)
        cue = sentences[index]
        if state.get("editing") != (index, cue.text):
            state.editing = (index, cue.text)
            state.edit = cue.text
        st.text_input("单句修改 · 回车或移开焦点同步到原稿", key="edit",
                      on_change=edit_sentence, args=(cue,))
        tag_controls(cue)
        with st.expander("上传素材 · 图片与代码"):
            st.file_uploader("选择文件，上传后在标签类型中选择图片或代码",
                             type=sorted(IMAGES | CODE), accept_multiple_files=True,
                             key="uploads", on_change=save_uploads)
            st.caption("素材保存在本机，可重复使用。代码只展示，不执行。")
        a, b, c = st.columns([1, 1, 1.3])
        listen = a.button("试听本句", width="stretch")
        single = b.button("预览本句", width="stretch")
        full = c.button("生成完整视频", type="primary", width="stretch")
        audio_key = (VOICE, cue.text, cue.speed)
        if listen:
            with st.spinner("正在配音…"):
                wav = BytesIO()
                sf.write(wav, speech(cue), RATE, format="WAV")
                state.preview = (audio_key, wav.getvalue())
        if state.get("preview") and state.preview[0] == audio_key:
            st.audio(state.preview[1], format="audio/wav")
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
            st.image(str(ROOT/"assets/studio.svg"), width="stretch")
        if state.get("export") and state.export[0] == (key, None):
            if not video or video[1]:
                if st.button("查看完整视频", width="stretch"):
                    state.video = state.export
                    st.rerun()
            with open(state.export[2], "rb") as file:
                st.download_button("下载 MP4 · 1080 × 1920", file, "jingzhe.mp4",
                                   "video/mp4", width="stretch", on_click="ignore")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, RuntimeError, ImportError, BrowserError, subprocess.SubprocessError) as error:
        st.error(f"生成失败，请检查素材、模型和 Chrome。{error}")
