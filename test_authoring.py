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

    @patch("writer.request_text")
    def test_generated_sources(self, request):
        source = "惊蛰说，先试听。见使用说明。"
        request.return_value = "[引用:先试听。|惊蛰]甲。[来源:使用说明]乙。"
        self.assertEqual(writer.generate(None, source, "改写并加标签"), request.return_value)
        for tag in ["引用:先导出。|惊蛰", "引用:先试听。|别人", "来源:未知资料"]:
            request.return_value = f"[{tag}]甲。"
            notices = []
            result = writer.generate(None, source, "改写并加标签", notices=notices)
            self.assertEqual(result, "[清屏]甲。")
            self.assertIn("原始材料", notices[0])

    def test_auto_card_recovery(self):
        notices = []
        text = "[列表:读、写、核对]甲。[对比:读：看书｜写：默写]乙。[列表:孤项]丙。"
        result = writer.clean_cards(text, "", notices)
        self.assertEqual(result, "[列表:读|写|核对]甲。[对比:读|看书|写|默写]乙。[清屏]丙。")
        self.assertEqual(len(notices), 1)
        self.assertIsNone(parse(result)[-1].card)
