from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from intro import ROOT


def video_downloads(page):
    return [b for b in page.get("download_button") if "MP4" in b.label]


class EditorTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        (root / "assets").symlink_to(ROOT / "assets")
        self.draft = root / "output/studio/draft.txt"
        self.draft.parent.mkdir(parents=True)
        self.draft.write_text("甲。甲。")
        self.enterContext(patch("intro.ROOT", root))
        self.enterContext(patch("speech_engine.load_tts"))
        self.enterContext(patch("writer.providers", return_value=[]))
        self.page = AppTest.from_file("app.py").run()

    def test_edit_duplicate_and_insert(self):
        page = self.page
        page.selectbox[0].select(1).run()
        page.text_input[0].input("乙。").run()
        self.assertEqual(self.draft.read_text(), "甲。乙。")
        page.button[0].click().run()
        self.assertEqual(self.draft.read_text(), "甲。[表情:默认]乙。")
        self.assertFalse(page.exception)

    def test_terms_do_not_freeze_a_split(self):
        page = self.page
        source = "甲乙丙丁戊己庚辛壬癸子丑寅卯。"
        page.text_area[0].input(source).run()
        page.selectbox[0].select(1).run()
        page.selectbox[1].select("术语").run()
        next(w for w in page.text_input if w.label == "本稿术语").input("己庚辛壬").run()
        next(w for w in page.button if w.label == "插入稿首").click().run()
        self.assertFalse(page.exception)
        self.assertEqual(self.draft.read_text(), "[术语:己庚辛壬]\n" + source)

    def test_invalid_script(self):
        self.page.text_area[0].input("甲。\n[动作:错]乙。").run()
        self.assertIn("第 2 行", self.page.info[-1].value)
        self.assertFalse(self.page.button)

    def test_upload_and_insert(self):
        page = self.page
        page.file_uploader[0].set_value(("demo.py", b"print(42)", "text/plain")).run()
        page.selectbox[1].select("代码").run()
        page.button[0].click().run()
        self.assertEqual(self.draft.read_text(), "[代码:demo.py]甲。甲。")

    def test_change_hides_previous_export(self):
        page = self.page
        def fake_render(folder, frames, cards, **kwargs):
            folder.mkdir(parents=True, exist_ok=True)
            (folder/"jingzhe.mp4").write_bytes(b"test")

        with patch("intro.timeline", return_value=[[0]]), patch("intro.render", fake_render):
            next(b for b in page.button if b.label == "生成完整视频").click().run()
        self.assertTrue(video_downloads(page))
        page.text_area[0].input("丙。").run()
        self.assertFalse(video_downloads(page))
        self.assertFalse(page.exception)

    def test_repeat_render_and_missing_file(self):
        page = self.page

        def fake_render(folder, frames, cards, **kwargs):
            folder.mkdir(parents=True, exist_ok=True)
            (folder/"jingzhe.mp4").write_bytes(b"test")

        def generate():
            next(b for b in page.button if b.label == "生成完整视频").click().run()
            self.assertFalse(page.exception)

        with patch("intro.timeline", return_value=[[0]]), patch("intro.render", side_effect=fake_render) as render:
            generate()
            generate()
            self.assertEqual(render.call_count, 1)
            Path(page.session_state["export"][2]).unlink()
            generate()
            self.assertEqual(render.call_count, 2)

    def test_stale_selection_label(self):
        page = self.page
        page.text_area[0].input("").run()
        page.session_state["selection"] = "02　旧句。"
        page.text_area[0].input("甲。乙。").run()
        self.assertFalse(page.exception)
        self.assertEqual(page.text_input[0].value, "甲。")
        page.text_area[0].input("丙。").run()
        self.assertFalse(page.exception)
        self.assertEqual(page.text_input[0].value, "丙。")

    def test_replace_draft_refreshes_first_sentence(self):
        page = self.page
        page.selectbox[0].select(1).run()
        previous_key = page.selectbox[0].key
        page.text_area[0].input("新开场。新结尾。").run()
        self.assertEqual(page.selectbox[0].value, 0)
        self.assertEqual(page.selectbox[0].options[0], "01　新开场。")
        self.assertEqual(page.text_input[0].value, "新开场。")
        self.assertNotEqual(page.selectbox[0].key, previous_key)
        page.text_area[0].input("又一次开场。新结尾。").run()
        self.assertEqual(page.text_input[0].value, "又一次开场。")
        self.assertEqual(page.selectbox[0].options[0], "01　又一次开场。")

    def test_writer_direct_submit(self):
        from writer import Provider
        page = self.page
        with patch("writer.providers", return_value=[Provider("Test", "https://example.com", "x", "")]), \
                patch("writer.generate", return_value="[表情:认真]候选稿。") as generate:
            page.run()
            button = next(b for b in page.button if b.label == "生成口播稿")
            self.assertFalse(button.disabled)
            page.text_area(key="source_material").input("原文")
            generate.assert_not_called()
            button.click().run()
            self.assertEqual(generate.call_args.args[1], "原文")
            self.assertEqual(self.draft.read_text(), "[表情:认真]候选稿。")
            self.assertEqual(page.text_area(key="draft").value, self.draft.read_text())
            self.assertEqual(len(page.text_area), 2)
            self.assertEqual(page.text_input[0].value, "候选稿。")
            page.text_input[0].input("修改后。").run()
            self.assertEqual(self.draft.read_text(), "[表情:认真]修改后。")
            generate.assert_called_once()
            generate.side_effect = ValueError("请求失败")
            next(b for b in page.button if b.label == "生成口播稿").click().run()
            self.assertEqual(self.draft.read_text(), "[表情:认真]修改后。")
            self.assertFalse(page.exception)

    def test_take_survives_export_and_undo(self):
        import numpy as np
        page = self.page

        def click(label):
            next(b for b in page.button if b.label == label).click().run()
            self.assertFalse(page.exception)

        def fake_render(folder, *args, **kwargs):
            folder.mkdir(parents=True, exist_ok=True)
            (folder/"jingzhe.mp4").write_bytes(b"test")

        page.selectbox[0].select(1).run()
        with patch("intro.speech", return_value=np.ones(100)) as speak, \
                patch("intro.timeline", return_value=[[0]]) as timeline, \
                patch("intro.render", fake_render):
            click("重新配音")
            take = speak.call_args.args[0].take
            self.assertTrue(take)
            click("生成完整视频")
            self.assertEqual([c.take for c in timeline.call_args.args[0]], ["", take])
            self.assertTrue(video_downloads(page))
            click("恢复上一版")
            self.assertFalse(speak.call_args.args[0].take)
            self.assertFalse(video_downloads(page))

    def test_rewrite_requires_acceptance(self):
        from writer import Provider
        page = self.page
        with patch("writer.providers", return_value=[Provider("Test", "https://example.com", "x", "")]), \
                patch("writer.request_text", return_value="乙。"):
            page.run()
            page.text_area(key="draft").input("甲。[表情:认真]甲。").run()
            next(s for s in page.selectbox if s.label.startswith("选择句子")).select(1).run()
            next(b for b in page.button if b.label == "生成改写建议").click().run()
            self.assertEqual(self.draft.read_text(), "甲。[表情:认真]甲。")
            next(b for b in page.button if b.label == "采用这句").click().run()
            self.assertFalse(page.exception)
            self.assertEqual(self.draft.read_text(), "甲。[表情:认真]乙。")

    def test_card_form(self):
        page = self.page
        page.selectbox[1].select("列表").run()
        self.assertTrue(page.button[0].disabled)
        page.text_input(key="card_列表_0").input("第一步")
        page.text_input(key="card_列表_1").input("第二步").run()
        self.assertFalse(page.button[0].disabled)
        page.button[0].click().run()
        self.assertEqual(self.draft.read_text(), "[列表:第一步|第二步]甲。甲。")
        self.assertFalse(page.exception)

    def test_chart_clipboard(self):
        page = self.page
        page.selectbox[1].select("图表").run()
        page.text_area(key="chart_table").input("月份\t收入\n一月\t10\n二月\t20").run()
        self.assertFalse(page.exception)
        page.radio[0].set_value("折线图").run()
        next(b for b in page.button if b.label == "插入图表").click().run()
        self.assertEqual(self.draft.read_text(), "[折线图:收入||一月:10|二月:20]甲。甲。")
        self.assertFalse(page.exception)

    def test_derivation_insert(self):
        page = self.page
        page.selectbox[1].select("推导").run()
        page.text_area[-1].input("2x+4=10\n2x=6\nx=3").run()
        next(b for b in page.button if b.label == "插入推导").click().run()
        self.assertEqual(self.draft.read_text(), "[推导:2x+4=10=>2x=6=>x=3]甲。甲。")

    def test_syntax_help_available_for_invalid_draft(self):
        from script import parse
        from syntax_help import EXAMPLES
        page = self.page
        page.text_area(key="draft").input("[错误标签]甲。").run()
        self.assertFalse(page.exception)
        self.assertEqual(page.get("popover")[0].proto.popover.label, "语法速查")
        self.assertEqual([tab.label for tab in page.tabs], ["写法", "表演", "卡片", "公式", "图表"])
        self.assertEqual(self.draft.read_text(), "[错误标签]甲。")
        for example in EXAMPLES.values():
            parse(example + "示例。")

    def test_theme_keeps_edits_and_rebuilds_export(self):
        import numpy as np
        page = self.page

        def click(label):
            next(b for b in page.button if b.label == label).click().run()
            self.assertFalse(page.exception)

        def fake_render(folder, *args, **kwargs):
            folder.mkdir(parents=True, exist_ok=True)
            (folder/"jingzhe.mp4").write_bytes(b"test")

        page.selectbox[0].select(1).run()
        with patch("intro.speech", return_value=np.ones(100)) as speak, \
                patch("intro.timeline", return_value=[[0]]) as timeline, \
                patch("intro.render", side_effect=fake_render) as render:
            click("重新配音")
            take = speak.call_args.args[0].take
            click("生成完整视频")
            self.assertEqual(render.call_args.kwargs["theme"], "day")
            page.radio(key="theme").set_value("night").run()
            self.assertFalse(video_downloads(page))
            self.assertEqual(page.selectbox[0].value, 1)
            self.assertEqual(self.draft.read_text(), "甲。甲。")
            self.assertEqual(render.call_count, 1)
            click("预览本句")
            self.assertEqual(render.call_args.kwargs["theme"], "night")
            click("生成完整视频")
            self.assertEqual(render.call_args.kwargs["theme"], "night")
            self.assertEqual(timeline.call_args.args[0][1].take, take)
            self.assertEqual(speak.call_count, 1)
            self.assertTrue(video_downloads(page))
        reopened = AppTest.from_file("app.py").run()
        self.assertEqual(reopened.radio(key="theme").value, "night")

    def test_publishing(self):
        from writer import Provider
        page = self.page
        with patch("writer.providers", return_value=[Provider("Test", "https://example.com", "x", "")]), \
                patch("publishing.generate_post", return_value=("新标题", "简介", "#甲 #乙 #丙")) as generate:
            page.run()
            generate.assert_not_called()
            self.assertTrue(any("PNG" in b.label for b in page.get("download_button")))
            next(b for b in page.button if b.label == "AI 生成发布文案").click().run()
            self.assertEqual(page.text_input(key="post_title").value, "新标题")
            page.text_input(key="post_body").input("手动编辑").run()
            self.assertEqual(page.radio(key="cover_aspect").options, ["3:4", "4:3"])
            page.radio(key="cover_aspect").set_value("4:3").run()
            self.assertTrue(any("1920 × 1440" in b.label for b in page.get("download_button")))
            self.assertEqual(page.text_input(key="post_title").value, "新标题")
            page.radio(key="theme").set_value("night").run()
            self.assertIn("手动编辑", page.code[-1].value)
            generate.assert_called_once()
            generate.side_effect = ValueError("失败")
            next(b for b in page.button if b.label == "AI 生成发布文案").click().run()
            self.assertEqual(page.text_input(key="post_body").value, "手动编辑")
            self.assertEqual(self.draft.read_text(), "甲。甲。")
            page.text_area(key="draft").input("新稿。").run()
            self.assertEqual(page.text_input(key="post_body").value, "")
            self.assertFalse(page.exception)

    def test_reading_does_not_change_subtitle(self):
        page = self.page
        def reading():
            return next(t for t in page.text_input if t.label.startswith("本句配音"))
        page.selectbox[0].select(1).run()
        reading().input("乙。").run()
        self.assertEqual(self.draft.read_text(), "甲。[读音:乙。]甲。")
        page.button[0].click().run()
        self.assertEqual(self.draft.read_text(), "甲。[表情:默认][读音:乙。]甲。")
        reading().input("").run()
        self.assertEqual(self.draft.read_text(), "甲。[表情:默认]甲。")
        reading().input("乙。").run()
        page.text_input[0].input("新字幕。").run()
        self.assertEqual(self.draft.read_text(), "甲。[表情:默认]新字幕。")
        self.assertFalse(page.exception)

    def test_reading_auto_split(self):
        from script import parse
        page = self.page
        raw = "很长的一句话需要自动分成不同的字幕才能放得下。"
        page.text_area(key="draft").input(raw).run()
        next(t for t in page.text_input if t.label.startswith("本句配音")).input("测试").run()
        cues = parse(self.draft.read_text())
        self.assertEqual(cues[0].reading, "测试")
        self.assertEqual("".join(c.text for c in cues), raw)
        self.assertFalse(cues[1].reading)

    def test_research_ui_and_recovery(self):
        from test_research import MODEL, TITLE, URL, PAGE, QUOTE, chat, reply
        import json
        page = self.page
        def generate():
            next(b for b in page.button if b.label == "生成口播稿").click().run()
            self.assertFalse(page.exception)

        with patch("writer.providers", return_value=[MODEL]), patch("requests.post") as post:
            page.run()
            self.assertFalse(page.toggle[0].value)
            page.toggle[0].set_value(True).run()
            post.assert_not_called()
            page.text_area(key="source_material").input("记忆")
            post.side_effect = [
                chat('{"queries":["memory"]}'), reply({"results": [{"url": URL}]}), reply(PAGE),
                chat("[来源:01]测试。[清屏]下一句。"),
                chat(json.dumps(dict(checks=[dict(line=1, source=1, status="支持", quote=QUOTE)])))]
            generate()
            self.assertIn(TITLE, page.code[-1].value)
            self.assertEqual(self.draft.read_text(), "[来源:参考文献 01|example.org]测试。[清屏]下一句。")
            self.assertEqual(post.call_count, 5)
            page = AppTest.from_file("app.py").run()
            self.assertFalse(page.exception)
            self.assertIn(TITLE, page.code[-1].value)
            self.assertEqual(post.call_count, 5)
            next(s for s in page.selectbox if s.label.startswith("选择句子")).select(1).run()
            next(b for b in page.button if b.label == "插入文献 01").click().run()
            self.assertEqual(self.draft.read_text().count("[来源:"), 2)
            page.text_area(key="draft").input("改动后。").run()
            page = AppTest.from_file("app.py").run()
            self.assertIn(TITLE, page.code[-1].value)
            self.assertTrue(any("已修改" in warning.value for warning in page.warning))
            page.toggle[0].set_value(True).run()
            page.text_area(key="source_material").input("新内容")
            post.side_effect = [chat('{"queries":["no results"]}'), reply({"results": []})]
            generate()
            self.assertTrue(page.error)
            self.assertEqual(self.draft.read_text(), "改动后。")
            self.assertIn(TITLE, page.code[-1].value)
            page.toggle[0].set_value(False).run()
            post.side_effect = [chat("普通稿。")]
            generate()
            self.assertEqual(self.draft.read_text(), "普通稿。")
            self.assertFalse(page.session_state["report"])
            self.assertFalse((self.draft.parent/"research.json").exists())
