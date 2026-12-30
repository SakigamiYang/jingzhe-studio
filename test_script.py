import unittest
from unittest.mock import patch
from tempfile import TemporaryDirectory
from pathlib import Path
from io import BytesIO

import numpy as np
import soundfile as sf

import intro
from script import parse


class ScriptTests(unittest.TestCase):
    def test_default_and_absolute_speed(self):
        cues = parse("甲。[语速:1]乙。\n丙。[语速:0.8]丁。[重置]戊。")
        self.assertEqual([cue.speed for cue in cues], [.9, 1, 1, .8, .9])

    def test_rules(self):
        cues = parse("大家好！为什么呢？[表情：认真][动作:摇头]真的？没错。[重置]再见！")
        self.assertEqual([c.action for c in cues], ["挥手", "", "摇头", "", "挥手"])
        self.assertEqual([c.emotion for c in cues], ["微笑", "疑惑", "认真", "认真", "微笑"])

    def test_errors(self):
        for tag in ["[表情:惊奇]", "[动作:挥手", "]", "[语速:0]", "[停顿:-2]", "[动作:点头]"]:
            with self.subTest(tag=tag), self.assertRaisesRegex(ValueError, "第 2 行"):
                parse("你好。\n"+tag)

    def test_timing(self):
        with TemporaryDirectory() as tmp, patch("intro.speech", return_value=np.ones(24000)):
            frames = list(intro.timeline(parse("甲。[停顿:0.5]乙。"), Path(tmp)))
            self.assertEqual(len(frames), 93)
            self.assertTrue(all(f[5:7] == [0, ""] for f in frames[30:45]))
            self.assertEqual(frames[45][6], "乙。")

    def test_cache_and_tempo(self):
        buf = BytesIO()
        sf.write(buf, .2*np.sin(np.arange(24000)*.05), 24000, format="WAV")
        with TemporaryDirectory() as tmp, patch("intro.load_tts", return_value=None), \
                patch("intro.synthesize", return_value=buf.getvalue()) as synth:
            a, b, c = parse("你好。[表情:微笑]你好。[语速:1.5]你好。")
            clips = [intro.speech(cue, Path(tmp)) for cue in [a,b,c]]
            self.assertEqual(synth.call_count, 2)
            self.assertLess(len(clips[2]), len(clips[1]))


if __name__ == "__main__":
    unittest.main()
