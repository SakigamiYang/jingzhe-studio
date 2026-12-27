"""Render a UTF-8 Jingzhe script locally."""
import argparse
from contextlib import contextmanager
from tempfile import TemporaryDirectory
import base64
from dataclasses import asdict
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import subprocess

import imageio_ffmpeg
import numpy as np
import soundfile as sf

from speech_engine import MODEL_DIR, REFERENCE_ID, VOICE, load_tts, synthesize
from authoring import spoken
from script import parse
from cards import install_cards, prepare

ROOT = Path(__file__).resolve().parent
FPS = 30
RATE = 24000
CACHE = ROOT / "output" / "speech"


@contextmanager
def staged(path):
    """Keep the last successful file until its replacement is complete."""
    with TemporaryDirectory(dir=path.parent, prefix=".render-") as directory:
        temp = Path(directory) / path.name
        yield temp
        if not temp.stat().st_size:
            raise ValueError(f"Empty output: {path.name}")
        temp.replace(path)


def read_clip(path):
    try:
        # A truncated PCM file can still be readable with a shorter frame count.
        with path.open("rb") as stream:
            header = stream.read(8)
        if header[:4] != b"RIFF" or int.from_bytes(header[4:], "little")+8 != path.stat().st_size:
            return None
        samples, rate = sf.read(path)
    except sf.LibsndfileError:
        return None
    if rate != RATE or samples.ndim != 1 or not np.isfinite(samples).all():
        return None
    active = np.flatnonzero(abs(samples) > .008)
    if active.size:
        return samples[max(0, active[0]-1200):active[-1]+1800]
    return None


def speech(cue, cache=CACHE):
    cache.mkdir(parents=True, exist_ok=True)
    words = cue.reading or spoken(cue.text)
    key = [MODEL_DIR.name, VOICE, REFERENCE_ID, "reference-v1", words, cue.speed]
    if cue.take:
        key.append(cue.take)
    path = cache / (sha256(json.dumps(key).encode()).hexdigest() + ".wav")
    if path.exists():
        clip = read_clip(path)
        if clip is not None:
            return clip
        print("Regenerating invalid cache for line", cue.line)
    print("Generate", cue.line, flush=True)
    with staged(path) as temp:
        wav = synthesize(load_tts(), words)
        if cue.speed != 1:
            wav = subprocess.run(
                [imageio_ffmpeg.get_ffmpeg_exe(), "-v", "error", "-i", "-",
                 "-af", f"atempo={cue.speed}", "-f", "wav", "-"],
                input=wav, capture_output=True, check=True).stdout
        samples, rate = sf.read(BytesIO(wav))
        if rate != RATE or not np.any(abs(samples) > .008):
            raise ValueError(f"第 {cue.line} 行：配音无效")
        sf.write(temp, samples, rate)
        clip = read_clip(temp)
        if clip is None:
            raise ValueError(f"第 {cue.line} 行：配音文件无效")
    return clip


def mouth_levels(path, width):
    # Only retain the 30 Hz envelope, not the entire 24 kHz waveform.
    with sf.SoundFile(path) as stream:
        rms = np.empty(len(stream)//width)
        offset = 0
        for block in stream.blocks(blocksize=width*256):
            values = np.sqrt(np.mean(block.reshape(-1, width)**2, axis=1))
            rms[offset:offset+len(values)] = values
            offset += len(values)
    voiced = rms[rms > .001]
    if not voiced.size:
        return np.zeros_like(rms)
    normalized = np.clip((rms-.003)/np.percentile(voiced, 95), 0, 1)
    return np.convolve(np.pad(normalized, 1), [.2, .55, .25], "valid")


def timeline(cues, out):
    out.mkdir(parents=True, exist_ok=True)
    width = RATE // FPS
    events = []
    with staged(out / "voice.wav") as wav, sf.SoundFile(wav, "w", RATE, 1) as track:
        for i, cue in enumerate(cues):
            start = track.tell()
            if cue.text:
                track.write(speech(cue))
            end = track.tell()
            gap = cue.pause
            if cue.text:
                if i == len(cues)-1:
                    gap = .6
                elif cues[i+1].text:
                    gap = .05 if cues[i+1].continuation else .18
            track.write(np.zeros(round(RATE*gap)))
            events.append(dict(**asdict(cue), start=start/RATE, speech_end=end/RATE,
                               end=track.tell()/RATE))
        track.write(np.zeros(-track.tell() % width))
    with staged(out / "timeline.json") as metadata:
        metadata.write_text(json.dumps(events, ensure_ascii=False, indent=2))
    levels = mouth_levels(out / "voice.wav", width)
    # Adjacent phrases sharing a card form a single uninterrupted animation.
    ids = {card: i for i, card in enumerate(dict.fromkeys(c.card for c in cues if c.card))}
    spans = []
    for cue, event in zip(cues, events):
        key = ids.get(cue.card, -1)
        if spans and spans[-1][0] == key:
            spans[-1][2] = event["end"]
            spans.append(spans[-1])
        else:
            spans.append([key, event["start"], event["end"], []])
        if (cue.card and cue.card.kind in {"推导", "列表", "对比", "柱状图", "折线图", "代码", "公式"}
                and cue.text and not cue.continuation):
            spans[-1][3].append(event["start"] - spans[-1][1])
    index = 0
    for frame, level in enumerate(levels):
        t = frame/FPS
        while index+1 < len(events) and t >= events[index]["end"]:
            index += 1
        e = events[index]
        u = t-e["start"]
        text = e["text"]
        caption = text if t < e["speech_end"] else ""
        card, start, end, starts = spans[index]
        yield [t, e["emotion"], e["action"], u, e["end"]-t,
               float(level) if caption else 0, caption, card, t-start, end-t, starts]


def studio_svg(theme="day"):
    scene = (ROOT / "assets/studio.svg").read_text()
    if theme == "night":
        return scene.replace("<!-- theme-layer -->", (ROOT / "assets/night.svg").read_text())
    if theme != "day":
        raise ValueError("未知工作室主题")
    return scene


def render(out, frames, cards, *, preview=False, progress=None, theme="day"):
    with staged(out / "jingzhe.mp4") as target:
        encode(target, out / "voice.wav", frames, cards, preview, progress, theme)


def encode(target, audio, frames, cards, preview, progress, theme):
    from playwright.sync_api import sync_playwright

    command = [imageio_ffmpeg.get_ffmpeg_exe(), "-loglevel", "error", "-y",
               "-f", "image2pipe", "-framerate", str(FPS), "-c:v", "mjpeg", "-i", "-",
               "-i", str(audio), "-c:v", "h264_videotoolbox",
               "-b:v", "7M", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k",
               "-movflags", "+faststart", str(target)]
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome", headless=True)
        viewport = {"width": 540, "height": 960} if preview else {"width": 1080, "height": 1920}
        page = browser.new_page(viewport=viewport)
        page.set_content("<!doctype html><style>body{margin:0}svg{display:block}</style>" +
                         studio_svg(theme))
        page.add_script_tag(path=str(ROOT / "assets/intro.js"))
        if preview:
            page.add_style_tag(content="body{width:1080px;height:1920px;transform:scale(.5);transform-origin:0 0}html{overflow:hidden}")
        install_cards(page, cards)
        page.evaluate("document.fonts.ready")
        session = page.context.new_cdp_session(page)
        with subprocess.Popen(command, stdin=subprocess.PIPE) as encoder:
            for index, frame in enumerate(frames, 1):
                page.evaluate("draw", frame)
                data = session.send("Page.captureScreenshot", {"format":"jpeg", "quality":95})
                encoder.stdin.write(base64.b64decode(data["data"]))
                if progress and (index % 10 == 0 or index == len(frames)):
                    progress(index / len(frames))
        if encoder.returncode:
            raise subprocess.CalledProcessError(encoder.returncode, command)
        browser.close()
    print(len(frames), "frames", len(frames)/FPS, "seconds")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("script", type=Path, nargs="?", default=ROOT/"examples/intro.txt")
    parser.add_argument("--theme", choices=("day", "night"), default="day")
    parser.add_argument("--audio-only", action="store_true")
    args = parser.parse_args()
    try:
        cues = parse(args.script.read_text(encoding="utf-8-sig"))
        cards = dict.fromkeys(c.card for c in cues if c.card)
        if not args.audio_only:
            for card in cards:
                cards[card] = prepare(card, args.script.parent)
    except ValueError as exc:
        parser.error(str(exc))
    out = ROOT / "output" / "renders" / args.script.stem
    frames = list(timeline(cues, out))
    if not args.audio_only:
        render(out, frames, cards, theme=args.theme)
    print(out)
