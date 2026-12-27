from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from intro import ROOT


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
        self.assertTrue(page.get("download_button"))
        page.text_area[0].input("丙。").run()
        self.assertFalse(page.get("download_button"))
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
            self.assertTrue(page.get("download_button"))
            click("恢复上一版")
            self.assertFalse(speak.call_args.args[0].take)
            self.assertFalse(page.get("download_button"))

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
