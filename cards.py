"""Prepare trusted local rendering assets, never execute uploaded code."""
import base64
from io import BytesIO
from pathlib import Path
import re

import charts
from script import CARD_FIELDS

from PIL import Image, ImageOps
from pygments import highlight
from pygments.formatters import HtmlFormatter
from pygments.lexers import get_lexer_for_filename
from pygments.util import ClassNotFound

ROOT = Path(__file__).resolve().parent
KATEX = ROOT / "node_modules/katex/dist"


def prepare(card, folder):
    if card.kind in charts.KINDS:
        data = charts.svg(card.kind, card.value).encode()
        return "data:image/svg+xml;base64," + base64.b64encode(data).decode()
    if card.kind == "推导":
        return card.value
    if card.kind in CARD_FIELDS:
        return card.fields()
    if card.kind in {"关键词", "公式"}:
        return card.value
    path = (folder / card.value).resolve()
    if not path.is_relative_to(folder.resolve()) or not path.is_file():
        raise ValueError(f"第 {card.line} 行：请使用稿件目录内的文件 {card.value}")
    try:
        if card.kind == "代码":
            if path.stat().st_size > 8192:
                raise ValueError("代码过长，请拆分")
            source = path.read_text(encoding="utf-8-sig").strip("\n").expandtabs(4)
            if not source.strip() or len(source.splitlines()) > 9:
                raise ValueError("请提供 1–9 行代码")
            return highlight(source, get_lexer_for_filename(path.name),
                             HtmlFormatter(nowrap=True, noclasses=True))
        with Image.open(path, formats=["PNG", "JPEG", "WEBP"]) as image:
            image.thumbnail((1500, 800))
            buf = BytesIO()
            ImageOps.exif_transpose(image).convert("RGBA").save(buf, "PNG")
            return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()
    except (OSError, ValueError, ClassNotFound) as exc:
        raise ValueError(f"第 {card.line} 行：{path.name} — {exc}") from exc


def install_cards(page, cards):
    if any(c.kind in ("公式", "推导") for c in cards):
        if not (KATEX / "katex.min.js").exists():
            raise ValueError("公式需要 KaTeX，请先运行 npm ci --ignore-scripts")
        page.add_script_tag(path=str(KATEX / "katex.min.js"))
        css = (KATEX / "katex.min.css").read_text()
        # set_content uses about:blank, so embed the fonts for offline playback.
        def embed(match):
            data = (KATEX / match[1]).read_bytes()
            return "url(data:font/woff2;base64," + base64.b64encode(data).decode() + ")"
        page.add_style_tag(content=re.sub(r"url\((fonts/[^)]+\.woff2)\)", embed, css))
    page.add_style_tag(path=str(ROOT / "assets/cards.css"))
    page.add_script_tag(path=str(ROOT / "assets/card_motion.js"))
    page.add_script_tag(path=str(ROOT / "assets/cards.js"))
    page.evaluate("prepareCards", [[c.kind, data, c.line] for c, data in cards.items()])
