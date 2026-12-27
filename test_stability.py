from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

import numpy as np
import soundfile as sf

import intro
from script import parse


class StabilityTests(TestCase):
    def setUp(self):
        self.out = Path(self.enterContext(TemporaryDirectory()))

    def test_failed_render_preserves_previous_video(self):
        path = self.out / "jingzhe.mp4"
        path.write_bytes(b"complete")

        def interrupt(target, *args):
            target.write_bytes(b"partial")
            raise BrokenPipeError

        with patch("intro.encode", interrupt), self.assertRaises(BrokenPipeError):
            intro.render(self.out, [], {})
        self.assertEqual(path.read_bytes(), b"complete")
        self.assertEqual(list(self.out.iterdir()), [path])

    def test_truncated_cache_regenerates_once(self):
        buf = BytesIO()
        sf.write(buf, np.ones(24000)*.3, 24000, format="WAV")
        cue = parse("测试。")[0]
        with patch("intro.load_tts", return_value=None), \
                patch("intro.synthesize", return_value=buf.getvalue()) as synth:
            original = intro.speech(cue, self.out)
            path = next(self.out.glob("*.wav"))
            path.write_bytes(path.read_bytes()[:500])
            for _ in range(2):
                np.testing.assert_array_equal(intro.speech(cue, self.out), original)
            self.assertEqual(synth.call_count, 2)

    def test_block_boundaries(self):
        width = 800
        path = self.out / "audio.wav"
        sf.write(path, np.random.default_rng(42).normal(0, .1, width*513), 24000)
        track, _ = sf.read(path)
        rms = np.sqrt(np.mean(track.reshape(-1, width)**2, axis=1))
        levels = np.clip((rms-.003)/np.percentile(rms, 95), 0, 1)
        expected = np.convolve(levels, [.2, .55, .25], "same")
        np.testing.assert_allclose(intro.mouth_levels(path, width), expected)

    def test_long_pauses_and_short_clip(self):
        with patch("intro.speech", return_value=np.array([.05])):
            frames = list(intro.timeline(parse("[停顿:60]甲。[停顿:0]"), self.out))
        self.assertEqual(len(frames), 1801)
        self.assertTrue(all(f[5] == 0 for f in frames[:1800]))


class SceneTests(TestCase):
    def test_studio_layers(self):
        from xml.etree import ElementTree
        for theme in ("day", "night"):
            root = ElementTree.fromstring(intro.studio_svg(theme))
            ids = [node.get("id") for node in root.iter() if node.get("id")]
            self.assertEqual(len(ids), len(set(ids)))
            self.assertEqual("night" in ids, theme == "night")
            for part in ("jingzhe", "lamp", "desk", "nameplate"):
                self.assertIn(part, ids)
