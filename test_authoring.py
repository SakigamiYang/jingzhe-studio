import json
import unittest
from unittest.mock import patch

from authoring import review, spoken
from script import parse
from subtitles import fits
import writer


class AuthoringTests(unittest.TestCase):
    def test_draft_terms(self):
        text = "甲乙丙丁戊己庚辛壬癸子丑寅卯。"
        term = "己庚辛壬"
        for tag in ("[术语:己庚辛壬]", "[关键词:己庚辛壬]", "[列表:甲乙|己庚辛壬]",
                    "[对比:甲乙|第一|己庚辛壬|第二]", "“己庚辛壬”"):
            source = "[表情:认真]" + text + "\n" + tag + "结束。"
            cues = parse(source)
            self.assertTrue(any(term in c.text for c in cues if c.line == 1))
            for c in cues:
                self.assertEqual(source[c.offset:c.offset+len(c.text)], c.text)
                self.assertEqual(c.emotion, "认真")
        self.assertFalse(any(term in c.text for c in parse(text)))
        with self.assertRaises(ValueError):
            parse("[术语:甲|乙]" + text)
        self.assertEqual([c.text for c in parse("[术语:己庚辛壬]己庚\n辛壬")], ["己庚", "辛壬"])
        self.assertFalse(any(c.text == "。" for c in parse("[术语:" + text[:-1] + "]" + text)))

    def test_generated_terms(self):
        notices = []
        self.assertEqual(writer.clean_cards("[术语:甲｜数学大一统]正文", "", notices),
                         "[术语:数学大一统]正文")
        self.assertTrue(notices)

    def test_long_card_warning(self):
        warnings = review(parse("[关键词:测试]" + "这是一段测试文字。" * 40))[1]
        self.assertEqual(sum("清屏" in w for w in warnings), 1)
        self.assertTrue(any("没有动作" in w for w in warnings))

    def test_numbers(self):
        for source, expected in [
            ("2026年增长12.50%", "二零二六年增长百分之十二点五零"),
            ("-0.003％", "负百分之零点零零三"),
            ("110%", "百分之一百一十"),
            ("1,010%", "百分之一千零一十"),
            ("10%-20%", "百分之十到百分之二十"),
            ("2026个", "2026个"),
            ("共123,456个", "共十二万三千四百五十六个"),
            ("-1,010.05元", "负一千零一十点零五元"),
            ("18,000,000行", "一千八百万行"),
            ("2,003,456", "二百万零三千四百五十六"),
            ("v1.2.3", "v1.2.3"),
        ]:
            self.assertEqual(spoken(source), expected)

    def test_quantities_keep_caption_boundaries(self):
        for phrase, target in [
            ("这里一共收录123,456个文件。", "123,456个"),
            ("还写了66年12月25日–26年12月25日，", "66年12月25日"),
            ("截至协调世界时的12月29日15时31分，八项检查里五项通过，零项被拒。", "12月29日"),
            ("挑战文件在Mathlib之上新增了约三万七千多行定义和术语。", "三万七千多行"),
            ("内存占用超过100 GB量级。", "100 GB"),
            ("涉及一千八百多万行代码需要逐步检查。", "一千八百多万行"),
        ]:
            with self.subTest(target=target):
                cues = parse(phrase)
                self.assertTrue(any(target in c.text for c in cues))
                self.assertEqual("".join(c.text for c in cues), phrase)
                self.assertTrue(all(fits(c.text) for c in cues))
                for cue in cues:
                    self.assertTrue(phrase.startswith(cue.text, cue.offset))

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
