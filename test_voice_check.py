from io import BytesIO
from unittest import TestCase
from unittest.mock import Mock, patch

import numpy as np
import soundfile as sf

from script import parse
from speech_engine import _generate
from subtitles import fits
from voice_check import Profile, assess, pitch


class VoiceTests(TestCase):
    def test_names_and_offsets(self):
        text = "Gemini 4 Carbon 和 Hydrogen，"
        cues = parse(text)
        self.assertEqual([c.text for c in cues], ["Gemini 4 Carbon", "和 Hydrogen，"])
        for c in cues:
            self.assertTrue(fits(c.text))
            self.assertTrue(text.startswith(c.text, c.offset))
        self.assertTrue(cues[1].continuation)
        self.assertTrue(fits("i"*20))
        self.assertFalse(fits("W"*20))
        self.assertEqual(parse("[读音:测试]Gemini 4 Carbon")[0].reading, "测试")
        self.assertEqual(len(parse("Gemini 4\nCarbon 和\nHydrogen，")), 3)

    def test_pitch(self):
        self.assertIsNone(pitch(np.zeros(16000)))
        for freq in (145, 260):
            self.assertAlmostEqual(pitch(np.sin(np.arange(16000)*2*np.pi*freq/16000)),
                                   freq, delta=3)

    def test_pitch_only_affects_borderline_matches(self):
        ref = Profile(np.array([1., 0.]), 258)
        def accepted(score, hz):
            vector = np.array([score, np.sqrt(1-score**2)])
            return assess(ref, Profile(vector, hz))[1]
        self.assertFalse(accepted(.19, 148))
        self.assertFalse(accepted(.5, 148))
        self.assertTrue(accepted(.5, 250))
        self.assertTrue(accepted(.5, None))
        self.assertTrue(accepted(.8, 148))

    @patch("speech_engine._sample")
    def test_retries_and_best_fallback(self, sample):
        speaker = Mock()
        speaker.reference = Profile(np.array([1., 0.]), 258)
        for scores, chosen, passed in [([.2, .8], 2, True), ([.1, .3, .2], 2, False)]:
            speaker.measure.side_effect = [
                Profile(np.array([s, np.sqrt(1-s*s)]), 148) for s in scores]
            sample.reset_mock()
            sample.side_effect = [np.full(2400, (i+1)*.1) for i in range(len(scores))]
            wav, ok = _generate((None, speaker), "Carbon 和")
            self.assertEqual(ok, passed)
            self.assertEqual(sample.call_count, len(scores))
            self.assertIs(sample.call_args.args[2], speaker.reference.vector)
            self.assertAlmostEqual(sf.read(BytesIO(wav))[0].mean(), chosen*.1, places=4)
