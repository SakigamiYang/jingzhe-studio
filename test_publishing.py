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
            self.assertEqual(root.attrib["width"], "1440")
            self.assertEqual(root.attrib["height"], "1920")
            self.assertFalse(root.findall(".//{*}script"))
        with self.assertRaises(ValueError):
            publishing.cover_svg("字"*25, "day")

    def test_cover_ratios_preserve_subject(self):
        for theme in ("day", "night"):
            original = ElementTree.fromstring(publishing.studio_svg(theme))
            for ratio, size in publishing.COVER_SIZES.items():
                root = ElementTree.fromstring(publishing.cover_svg("一只狗的九次进化", theme, ratio))
                lines = root.findall(".//*[@id='cover']/{*}text")[1:]
                self.assertEqual(len(lines), 2)
                self.assertEqual(len({line.attrib["fill"] for line in lines}), 1)
                self.assertEqual(tuple(int(root.get(k)) for k in ("width", "height")), size)
                x, y, w, h = map(float, root.get("viewBox").split())
                self.assertAlmostEqual(x + w/2, 940.5/2)
                self.assertAlmostEqual(w/h, size[0]/size[1])
                self.assertEqual((y, h), (0, 1672))
                for part in ("jingzhe", "microphone", "coffee", "lamp", "paws"):
                    selector = f".//*[@id='{part}']"
                    self.assertEqual(ElementTree.tostring(root.find(selector)),
                                     ElementTree.tostring(original.find(selector)))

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
    def test_topic_hints(self, request):
        cues = parse("[关键词:数学大一统]OpenAI 发布了论文。这个方向值得关注。[清屏]也许这是科技革命的开端。")
        request.return_value = '{"title":"新进展","description":"数学研究","hashtags":["数学大一统","OpenAI","AI","科技革命","人工智能"]}'
        tags = publishing.generate_post(None, cues)[2]
        self.assertEqual(tags, "#数学大一统 #OpenAI #AI #科技革命 #人工智能")
        _, source, prompt = request.call_args.args
        self.assertEqual(source.count("数学大一统"), 1)
        self.assertIn("科技革命的开端", source)
        self.assertIn("前两个话题优先", prompt)

    @patch("writer.request_text")
    def test_bad_payload(self, request):
        for raw in ["bad", "null", "{}", '{"title":3,"description":[],"hashtags":false}',
                    '{"title":"a","description":"b","hashtags":["a","a","b"]}']:
            request.return_value = raw
            with self.assertRaises(ValueError):
                publishing.generate_post(None, parse("你好。"))
