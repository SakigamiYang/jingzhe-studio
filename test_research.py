import json
from unittest import TestCase
from unittest.mock import Mock, patch

import research
from script import parse
from writer import Provider, clean_cards

MODEL = Provider("Test", research.BASE, "test-model", "test-token")
TITLE = "A sufficiently long publication title that would never fit the original source card"
QUOTE = "The experimental group retained more words than the control group."
URL = "https://example.org/study"
PAGE = {"title": TITLE, "content": "A. Author\n10.1234/abc\n" + QUOTE}


def reply(data):
    response = Mock(status_code=200)
    response.json.return_value = data
    return response


def chat(text):
    return reply({"choices": [{"message": {"content": text}}]})


class ResearchTests(TestCase):
    @patch("requests.post")
    def test_pipeline(self, post):
        row = dict(url=URL, title=TITLE, date="2025-02-01", snippet="DO NOT RELY ON SNIPPETS")
        post.side_effect = [
            chat('{"queries":["memory"]}'), reply({"results": [row]}), reply(PAGE),
            chat("[来源:01]实验组记住了更多词。"),
            chat(json.dumps(dict(checks=[dict(line=1, source=1, status="支持", quote=QUOTE)],
                                 metadata=[dict(source=1, author="A. Author", doi="10.1234/abc")])))]
        usage = research.Usage()
        draft, report = research.generate(MODEL, "记忆", 30, "自动", usage, lambda _: None)
        self.assertEqual(usage, research.Usage(3, 1, 1))
        self.assertEqual(parse(draft)[0].card.value, "参考文献 01|example.org · 2025")
        self.assertEqual(report["checks"][0]["status"], "支持")
        self.assertNotIn("content", report["pages"][0])
        refs = research.references(report["pages"])
        for item in (TITLE, URL, "A. Author", "10.1234/abc"):
            self.assertIn(item, refs)
        calls = post.call_args_list
        self.assertEqual(calls[1].args[0], research.BASE+"/v1/tools/search")
        self.assertEqual(calls[2].kwargs["json"], {"url": URL})
        self.assertTrue(calls[1].kwargs["json"]["query"].endswith(" lang:en"))
        self.assertFalse(any(c.kwargs["allow_redirects"] for c in calls))
        messages = calls[3].kwargs["json"]["messages"]
        self.assertIn("[来源:01]", messages[0]["content"])
        self.assertIn(QUOTE, messages[1]["content"])
        self.assertNotIn("SNIPPETS", messages[1]["content"])

    @patch("writer.request_text")
    def test_missing_and_conflicting_evidence(self, request):
        request.return_value = json.dumps(dict(checks=[
            dict(line=1, source=99, quote=QUOTE, status="支持"),
            dict(line=1, source=1, quote="This quote was invented.", status="支持"),
            dict(line=1, source=1, quote=QUOTE, status="冲突")]))
        result = research.verify(MODEL, [PAGE.copy()], "结论。", research.Usage())
        self.assertEqual([r["status"] for r in result], ["证据不足", "证据不足", "冲突"])
        warnings = []
        self.assertEqual(clean_cards("[来源:99]结论。", "", warnings,
                                     [{"id": 1, "card": "参考文献 01|期刊"}]), "[清屏]结论。")
        self.assertTrue(warnings)

    @patch("requests.post")
    def test_no_external_key_leak(self, post):
        for base in ["https://example.org", "https://api.deepseek.com.evil.org"]:
            with self.assertRaises(ValueError):
                research.generate(Provider("X", base, "test", "secret"), "测试", 0,
                                  "自动", research.Usage(), lambda _: None)
        post.assert_not_called()
        for url in ["file:///tmp/x", "http://127.0.0.1/x", "http://localhost",
                    "https://user:pass@example.com/", "https://example.cn"]:
            self.assertIsNone(research.public_host(url))

    @patch("requests.post")
    def test_request_limits_and_failed_fetch(self, post):
        rows = [{"url": f"https://site{i}.org/p"} for i in range(8)]
        post.side_effect = [chat('{"queries":["one","two","three"]}'),
                            reply({"results": rows}), reply({"results": rows}),
                            Mock(status_code=404), reply({"content": ""}), Mock(status_code=404)]
        usage = research.Usage()
        with self.assertRaisesRegex(ValueError, "正文"):
            research.generate(MODEL, "主题", 0, "自动", usage, lambda _: None)
        self.assertEqual(usage, research.Usage(1, 2, 3))
        self.assertEqual(post.call_count, 6)
