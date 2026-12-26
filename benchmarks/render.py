"""Time deterministic SVG capture and H.264/AAC encoding together."""
import argparse
import base64
from pathlib import Path
import subprocess
from time import perf_counter

import imageio_ffmpeg
import numpy as np
from playwright.sync_api import sync_playwright
import soundfile as sf

FPS = 30
FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()


def benchmark(page, session, audio, seconds, codec):
    output = audio.with_name(f"bench-{seconds}-{codec}.mp4")
    samples, sr = sf.read(audio)
    start = perf_counter()
    options = ["-b:v", "6M"] if codec == "h264_videotoolbox" else ["-preset", "veryfast", "-crf", "19"]
    command = [FFMPEG, "-nostdin", "-loglevel", "error", "-f", "image2pipe", "-framerate", str(FPS),
               "-c:v", "mjpeg", "-i", "-", "-stream_loop", "-1", "-i", str(audio),
               "-t", str(seconds), "-c:v", codec, *options, "-pix_fmt", "yuv420p",
               "-c:a", "aac", "-b:a", "96k", "-n", str(output)]
    capture = 0
    with subprocess.Popen(command, stdin=subprocess.PIPE) as encoder:
        for i in range(seconds * FPS):
            t = i / FPS
            pos = int(t * sr) % len(samples)
            level = min(1., float(np.sqrt(np.mean(samples[pos:pos+sr//FPS] ** 2))) * 9)
            before = perf_counter()
            page.evaluate("draw", [t, level, pos / len(samples)])
            data = session.send("Page.captureScreenshot", {"format":"jpeg", "quality":92, "optimizeForSpeed":True})
            capture += perf_counter() - before
            encoder.stdin.write(base64.b64decode(data["data"]))
        encoder.stdin.close()
    if encoder.returncode:
        raise RuntimeError(f"Encoding failed: {codec}")
    elapsed = perf_counter() - start
    print(output.name, f"{elapsed:.2f}s {seconds*FPS/elapsed:.2f} fps capture={capture:.2f}s", flush=True)
    subprocess.run([FFMPEG, "-v", "error", "-xerror", "-i", str(output), "-map", "0:v", "-map", "0:a",
                    "-f", "null", "-"], check=True)


if __name__ == "__main__":

    parser = argparse.ArgumentParser()
    parser.add_argument("audio", type=Path)
    args = parser.parse_args()
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome", headless=True)
        page = browser.new_page(viewport={"width":1080, "height":1920})
        page.set_content(Path(__file__).with_name("scene.html").read_text())
        page.evaluate("document.fonts.ready")
        session = page.context.new_cdp_session(page)
        for seconds, codec in [(15, "h264_videotoolbox"), (15, "libx264"), (60, "h264_videotoolbox")]:
            benchmark(page, session, args.audio, seconds, codec)
        browser.close()
