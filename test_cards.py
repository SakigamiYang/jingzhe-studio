from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import numpy as np
from PIL import Image

from cards import prepare
from script import parse
from intro import timeline


class CardTests(unittest.TestCase):
    def test_persistence(self):
        cues = parse(r"[公式：\sqrt[3]{8}]甲。[停顿:0.5]乙。[清屏]丙。")
        self.assertEqual(cues[0].card.value, r"\sqrt[3]{8}")
        self.assertIsNone(cues[-1].card)
        with TemporaryDirectory() as tmp, patch("intro.speech", return_value=np.ones(24000)):
            frames = list(timeline(cues, Path(tmp)))
        self.assertEqual(frames[45][7:9], [0, 1.5])
        self.assertEqual(frames[-1][7], -1)

    def test_assets(self):
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            Image.new("RGBA", (16, 16)).save(folder/"icon.png")
            (folder/"demo.py").write_text('print("<script>")')
            cues = parse("[图片:icon.png]图。[代码:demo.py]代码。")
            self.assertTrue(prepare(cues[0].card, folder).startswith("data:image/png;"))
            self.assertNotIn("<script>", prepare(cues[1].card, folder))
            with self.assertRaises(ValueError):
                prepare(parse("[图片:../other.png]图。")[0].card, folder)

    def test_tags(self):
        cues = parse("[关键词:你好：世界]甲。[公式:x]乙。[重置]丙。")
        self.assertEqual(cues[0].card.value, "你好：世界")
        self.assertEqual(cues[1].card.kind, "公式")
        self.assertIsNone(cues[2].card)
        with self.assertRaises(ValueError):
            parse("[图片:]图。")

    def test_structured_cards(self):
        for kind, fields in [
            ("对比", ["甲", "先读取", "乙", "后写入"]),
            ("列表", ["输入", "计算", "输出"]),
            ("引用", ["<script>原文", "作者"]),
            ("来源", ["资料名称"]),
        ]:
            with self.subTest(kind=kind):
                cues = parse(f"[{kind}:{' | '.join(fields)}]甲。[停顿:0.3]乙。[清屏]丙。")
                self.assertEqual(prepare(cues[0].card, Path(".")), fields)
                self.assertEqual(cues[0].card, cues[2].card)
                self.assertIsNone(cues[-1].card)

    def test_invalid_fields(self):
        for value in ["列表:甲", "列表:甲||乙", "对比:甲|乙", "引用:|作者",
                      "来源:甲|乙|丙", "引用:" + "字"*49, "列表:一|二|三|四|五"]:
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, "第 2 行"):
                parse(f"甲。\n[{value}]乙。")
