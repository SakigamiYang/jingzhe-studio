import unittest
from unittest.mock import patch
from xml.etree import ElementTree

import publishing
from script import parse
from writer import Provider


class PublishingTests(unittest.TestCase):
    def test_title_and_art(self):
        self.assertEqual(publishing.default_title(parse("[关键词:测试]大家好。")), "测试")
        self.assertEqual(publishing.title_lines("为什么读完就忘？"), ["为什么", "读完就忘？"])
        for theme in ("day", "night"):
            root = ElementTree.fromstring(publishing.cover_svg("<script>&", theme))
            self.assertEqual(root.attrib["width"], "1080")
            self.assertEqual(root.attrib["height"], "1920")
            self.assertFalse(root.findall(".//{*}script"))
        with self.assertRaises(ValueError):
            publishing.cover_svg("字"*25, "day")

    @patch("writer.requests.post")
    def test_one_request_for_spoken_text(self, post):
        provider = Provider("Test", "https://example.com", "x", "test", thinking="disabled")
        response = post.return_value
        response.status_code = 200
        raw = '{"title":"读书","description":"试试回忆","hashtags":["#学习","阅读","读书"]}'
        response.json.return_value = {"choices": [{"message": {"content": raw}}]}
        cues = parse("[图片:private.jpg]甲。[停顿:1]乙。")
        self.assertEqual(publishing.generate_post(provider, cues), ("读书", "试试回忆", "#学习 #阅读 #读书"))
        post.assert_called_once()
        data = post.call_args.kwargs["json"]
        self.assertEqual(data["messages"][1]["content"], "甲。\n乙。")
        self.assertEqual(data["thinking"], {"type": "disabled"})

    @patch("writer.request_text")
    def test_bad_payload(self, request):
        for raw in ["bad", "null", "{}", '{"title":3,"description":[],"hashtags":false}',
                    '{"title":"a","description":"b","hashtags":["a","a","b"]}']:
            request.return_value = raw
            with self.assertRaises(ValueError):
                publishing.generate_post(None, parse("你好。"))
