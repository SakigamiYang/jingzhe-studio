import json
import unittest
from unittest.mock import patch

from authoring import review, spoken
from script import parse
import writer


class AuthoringTests(unittest.TestCase):
    def test_numbers(self):
        for source, expected in [
            ("2026年增长12.50%", "二零二六年增长百分之十二点五零"),
            ("-0.003％", "负百分之零点零零三"),
            ("110%", "百分之一百一十"),
            ("1,010%", "百分之一千零一十"),
            ("10%-20%", "百分之十到百分之二十"),
            ("2026个", "2026个"),
        ]:
            self.assertEqual(spoken(source), expected)

    def test_review(self):
        cues = parse("[语速:0.5]测试[停顿:2]测试")
        duration, issues = review(cues, 60)
        self.assertAlmostEqual(duration, 4.6)
        self.assertEqual(len(issues), 2)

    @patch("writer.request_text", return_value="好。")
    def test_mode(self, request):
        writer.generate(None, "原文", "改写并加标签", target=90)
        self.assertIn("目标约 90 秒", request.call_args.args[2])
        writer.generate(None, "原文", "只加标签", target=90)
        self.assertNotIn("目标约 90 秒", request.call_args.args[2])

    @patch("writer.request_text")
    def test_context_and_invalid_response(self, request):
        cues = parse("甲。乙。丙。丁。")
        for bad in ["[重置]乙。", "乙。乙。", "字"*15, "。"]:
            request.return_value = bad
            with self.assertRaises(ValueError):
                writer.rewrite(None, cues, 1, "更短")
        self.assertEqual(list(json.loads(request.call_args.args[1]).values()), ["甲。", "乙。", "丙。"])
