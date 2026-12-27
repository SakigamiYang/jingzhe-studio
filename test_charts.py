import unittest
from pathlib import Path
from xml.etree import ElementTree

import charts
from cards import prepare
from script import parse


class ChartTests(unittest.TestCase):
    def test_paste(self):
        value = charts.table("季度\t收入\r\nQ1\t1,250\r\nQ2\t-80.50\r\n", unit="万元")
        self.assertEqual(value, "收入|万元|Q1:1250|Q2:-80.50")
        self.assertEqual(charts.table('甲,0%\n乙,2.50％'), "数据对比|%|甲:0|乙:2.50")
        self.assertEqual(charts.table('甲,"1,250"\n乙,25'), "数据对比||甲:1250|乙:25")

    def test_boundaries(self):
        for raw in ["甲,1", "甲,1\n甲,2", "甲,\n乙,2\n丙,3", "甲,1%\n乙,2",
                    "甲,1,2\n乙,3,4", "甲,NaN\n乙,3\n丙,5", "甲|乙,1\n丙,2",
                    "\n".join(f"{n},{n}" for n in range(7))]:
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                charts.table(raw)
        with self.assertRaisesRegex(ValueError, "第 2 行"):
            parse("第一句。\n[折线图:收入|元|甲:1|乙:错]看图。")

    def test_render(self):
        for kind in charts.KINDS:
            for series in ["甲:0|乙:0", "甲:-5|乙:2", "甲:-5|乙:-1"]:
                value = "A&B||" + series
                cues = parse(f"[{kind}:{value}]甲。乙。[清屏]丙。")
                self.assertEqual(cues[0].card, cues[1].card)
                self.assertIsNone(cues[2].card)
                self.assertTrue(prepare(cues[0].card, Path(".")).startswith("data:image/svg+xml;"))
                root = ElementTree.fromstring(charts.svg(kind, value))
                self.assertIn("A&B", list(root.itertext()))

    def test_derivation(self):
        cues = parse("[推导:2x=6=>x=3]甲。[停顿:1]乙。")
        self.assertEqual(cues[0].card, cues[-1].card)
        for value in ["x", "x=>", "1=>2=>3=>4"]:
            with self.assertRaises(ValueError):
                parse(f"[推导:{value}]甲。")

    def test_derivation_uses_speech_boundaries(self):
        from tempfile import TemporaryDirectory
        from unittest.mock import patch
        import numpy as np
        from intro import RATE, timeline

        cues = parse("[推导:x+1=2=>x=1]甲。[停顿:0.5]乙。")
        with TemporaryDirectory() as tmp, patch("intro.speech", side_effect=[
                np.ones(RATE), np.ones(RATE*3)]):
            frames = list(timeline(cues, Path(tmp)))
        self.assertEqual(frames[0][10], [0, 1.5])
        self.assertEqual(frames[-1][10], [0, 1.5])
