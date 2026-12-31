from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
import requests

import writer
from script import parse
from subtitles import LIMIT


class WriterTests(unittest.TestCase):
    def setUp(self):
        self.provider = writer.Provider("Test", "https://example.com/v1", "demo", "test-token")

    @patch("writer.requests.post")
    def test_drafting_prompt_covers_script_vocabulary(self, post):
        from charts import KINDS
        from script import ACTIONS, CARD_FIELDS, EMOTIONS

        post.return_value.status_code = 200
        post.return_value.json.return_value = {"choices": [{"message": {"content": "你好。"}}]}
        writer.generate(self.provider, "测试", "改写并加标签")
        prompt = post.call_args.kwargs["json"]["messages"][0]["content"]
        self.assertIn("不写千位分隔逗号", prompt)
        self.assertIn("不得取整", prompt)
        self.assertIn("列表每项一句", prompt)
        self.assertIn("英文和数字按字宽计算", prompt)
        self.assertIn("[语速:0.9] 恢复默认", prompt)
        self.assertIn("不添加动画标签", prompt)
        for name in (*ACTIONS, *EMOTIONS):
            self.assertIn(name, prompt)
        for tag in (*CARD_FIELDS, *KINDS, "图片", "代码", "公式", "推导", "关键词",
                    "动作", "表情", "语速", "停顿", "读音", "术语"):
            self.assertIn(f"[{tag}:", prompt)
        for tag in ("[清屏]", "[重置]"):
            self.assertIn(tag, prompt)

    def test_examples(self):
        options = writer.providers(Path("llm.example.json"))
        self.assertEqual([o.name for o in options], ["DeepSeek · 快速", "DeepSeek · 深度思考"])
        with patch("writer.requests.post") as post, self.assertRaises(ValueError):
            writer.generate(options[0], "测试", "只加标签")
        post.assert_not_called()

    @patch("writer.requests.post")
    def test_deepseek_modes(self, post):
        from dataclasses import replace
        post.return_value.status_code = 200
        post.return_value.json.return_value = {"choices": [{"message": {"content": "你好。"}}]}
        quick, deep = writer.providers(Path("llm.example.json"))
        for option in (quick, deep):
            writer.generate(replace(option, api_key="test"), "你好", "只加标签")
        first, second = [call.kwargs["json"] for call in post.call_args_list]
        self.assertEqual(first["thinking"], {"type": "disabled"})
        self.assertNotIn("reasoning_effort", first)
        self.assertEqual(second["thinking"], {"type": "enabled"})
        self.assertEqual(second["reasoning_effort"], "high")

    def test_invalid_config(self):
        with TemporaryDirectory() as folder:
            path = Path(folder)/"config"
            for value in ["{", "{}", '[{"name":"broken"}]']:
                path.write_text(value)
                with self.assertRaises(ValueError):
                    writer.providers(path)

    @patch("writer.requests.post")
    def test_request(self, post):
        response = post.return_value
        response.status_code = 200
        response.json.return_value = {"choices":[{"message":{"content":"```text\n你好。\n```"}}]}
        self.assertEqual(writer.generate(self.provider, "测试素材", "只加标签"), "你好。")
        self.assertEqual(post.call_args.args[0], "https://example.com/v1/chat/completions")
        self.assertEqual(post.call_args.kwargs["json"]["messages"][1]["content"], "测试素材")
        self.assertFalse(post.call_args.kwargs["allow_redirects"])
        post.side_effect = requests.Timeout("test-token")
        with self.assertRaises(ValueError) as error:
            writer.generate(self.provider, "测试", "只加标签")
        self.assertNotIn("test-token", str(error.exception))


class SubtitleTests(unittest.TestCase):
    def test_inheritance(self):
        source = "[动作:点头][表情:思考][语速:0.95][关键词:测试]" + "这是同一个长句，"*10 + "最后一段。"
        cues = parse(source)
        self.assertGreater(len(cues), 2)
        self.assertEqual([c.action for c in cues if c.action], ["点头"])
        for c in cues:
            self.assertEqual((c.emotion, c.speed, c.card.value), ("思考", .95, "测试"))
            self.assertEqual(source[c.offset:c.offset+len(c.text)], c.text)

    def test_boundaries(self):
        for size in (1, 14, 15, 16, 17, 31, 32, 33, 65, 500):
            text = "甲"*size
            cues = parse(text)
            self.assertEqual("".join(c.text for c in cues), text)
            for cue in cues:
                self.assertNotIn("\n", cue.text)
                self.assertLessEqual(len(cue.text), LIMIT)
