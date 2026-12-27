from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import numpy as np
import soundfile as sf

import intro
import writer
from authoring import spoken, review
from script import parse


class ReadingTests(unittest.TestCase):
    def test_override_scope(self):
        cues = parse("[表情:微笑][读音：惊蛰 Studio]Jingzhe Studio\n[读音:人工智能。]AI。继续。")
        self.assertEqual([c.text for c in cues], ["Jingzhe Studio", "AI。", "继续。"])
        self.assertEqual([c.reading for c in cues], ["惊蛰 Studio", "人工智能。", ""])
        self.assertEqual(spoken("欢迎来到Jingzhe Studio"), "欢迎来到惊蛰 Studio")
        self.assertEqual(spoken("JingzheX"), "JingzheX")
        self.assertGreater(review(parse("[读音:人工智能。]AI。"))[0], review(parse("AI。"))[0])

    def test_invalid_readings(self):
        for text in ("[读音:]甲", "[读音:甲]", "[读音:甲]\n乙", "[读音:甲][读音:乙]甲",
                     "[读音:甲]"+"字"*15, "[读音:"+"字"*49+"]甲"):
            with self.subTest(text=text), self.assertRaisesRegex(ValueError, "第 1 行"):
                parse(text)

    def test_audio_cache_and_timeline(self):
        buf = BytesIO()
        sf.write(buf, np.ones(intro.RATE)*.2, intro.RATE, format="WAV")
        cues = parse("[读音:人工智能。]AI。\n[读音:诶爱。]AI。")
        with TemporaryDirectory() as folder, patch("intro.load_tts"), \
                patch("intro.synthesize", return_value=buf.getvalue()) as synth:
            for cue in [*cues, cues[0]]:
                intro.speech(cue, Path(folder))
            self.assertEqual([c.args[1] for c in synth.call_args_list], ["人工智能。", "诶爱。"])
            with patch("intro.speech", return_value=np.ones(intro.RATE)):
                frames = list(intro.timeline(cues, Path(folder)))
            self.assertEqual({f[6] for f in frames if f[6]}, {"AI。"})

    @patch("writer.request_text", return_value="测试。")
    def test_style_and_persona(self, request):
        writer.generate(None, "测试", "改写并加标签", style="哲学思辨")
        prompt = request.call_args.args[2]
        self.assertIn(writer.persona(), prompt)
        self.assertIn(writer.STYLES["哲学思辨"], prompt)
        self.assertIn("[读音:惊蛰 Studio]", prompt)
        writer.generate(None, "测试", "只加标签", style="哲学思辨")
        prompt = request.call_args.args[2]
        self.assertNotIn(writer.persona(), prompt)
        self.assertNotIn(writer.STYLES["哲学思辨"], prompt)
