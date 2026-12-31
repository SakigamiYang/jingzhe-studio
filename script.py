"""Parse line-oriented Mandarin scripts before loading any models."""
from dataclasses import dataclass
import re

import charts
from subtitles import LIMIT, draft_terms, fits, split_clips

DEFAULT_SPEED = 0.9
EMOTIONS = "默认 微笑 开心 认真 疑惑 惊讶 思考 无语 无奈 生气 得意 坏笑".split()
ACTIONS = "点头 摇头 歪头 挥手 摊手 指向上方 看向上方 抖耳朵".split()


# Required field count followed by (label, character limit) pairs.
CARD_FIELDS = {
    "对比": (4, [("左标题", 8), ("左说明", 16), ("右标题", 8), ("右说明", 16)]),
    "列表": (2, [(f"第 {i} 项", 16) for i in range(1, 5)]),
    "引用": (1, [("原文", 48), ("署名或出处", 18)]),
    "来源": (1, [("资料名称", 32), ("作者、机构或日期", 24)]),
}


@dataclass(frozen=True)
class Card:
    kind: str
    value: str
    line: int

    def fields(self) -> list[str]:
        required, specs = CARD_FIELDS[self.kind]
        parts = [part.strip() for part in self.value.split("|")]
        if not required <= len(parts) <= len(specs) or not all(parts):
            expected = " | ".join(label for label, _ in specs)
            raise ValueError(f"第 {self.line} 行：{self.kind}格式为 {expected}，前 {required} 项必填")
        for part, (label, limit) in zip(parts, specs):
            if len(part) > limit or any(c in part for c in "[]"):
                raise ValueError(f"第 {self.line} 行：{label}最多 {limit} 字，不含方括号")
        return parts


@dataclass(frozen=True)
class Cue:
    text: str
    emotion: str
    action: str
    speed: float
    line: int
    pause: float = 0
    card: Card | None = None
    offset: int = 0
    continuation: bool = False
    take: str = ""
    reading: str = ""
    reading_offset: int = -1


def automatic(text):
    if re.search("大家好|再见|下期见", text):
        return "微笑", "挥手"
    if re.search("[?？]|为什么|怎么回事", text):
        return "疑惑", "歪头"
    if re.search("没错|确实|当然", text):
        return "认真", "点头"
    if "！" in text or "!" in text:
        return "惊讶", "抖耳朵"
    if "但是" in text or "然而" in text:
        return "认真", ""
    return "默认", ""


def parse(source):
    terms = draft_terms(source)
    cues = []
    card = None
    emotion = action = ""
    speed = DEFAULT_SPEED
    last_auto = -2
    count = 0
    cursor = 0
    for line, raw in enumerate(source.splitlines(keepends=True), 1):
        reading = ""
        reading_offset = -1
        for token in re.findall(r"\[(?:[^\[\]]|\[[^\[\]]*\])*\]|[\[\]]|[^\[\]]+", raw):
            pos = cursor
            cursor += len(token)
            if token.startswith(("[", "]")):
                if reading:
                    raise ValueError(f"第 {line} 行：读音标签必须紧贴字幕，其他标签放在它前面")
                tag, _, value = re.sub("[：:]", ":", token[1:-1], count=1).partition(":")
                value = value.strip()
                if tag in {"图片", "公式", "关键词", "代码"} and value:
                    card = Card(tag, value, line)
                elif tag in charts.KINDS:
                    try:
                        charts.decode(value)
                    except ValueError as exc:
                        raise ValueError(f"第 {line} 行：{exc}") from exc
                    card = Card(tag, value, line)
                elif tag == "术语":
                    if any(not 2 <= len(term.strip()) <= LIMIT or "[" in term or "]" in term
                           for term in value.split("|")):
                        raise ValueError(f"第 {line} 行：每个术语需为 2–{LIMIT} 字，用半角竖线分隔")
                elif tag == "读音":
                    if (not re.search(r"\w", value) or len(value) > 48
                            or "[" in value or "]" in value):
                        raise ValueError(f"第 {line} 行：读音需为 1–48 字的纯文本")
                    reading, reading_offset = value, pos
                elif tag == "推导":
                    steps = value.split("=>")
                    if not 2 <= len(steps) <= 3 or not all(step.strip() for step in steps):
                        raise ValueError(f"第 {line} 行：推导需要 2–3 步，用 => 分隔")
                    card = Card(tag, value, line)
                elif tag in CARD_FIELDS:
                    card = Card(tag, value, line)
                    card.fields()
                elif token == "[清屏]":
                    card = None
                elif token == "[重置]":
                    card = None
                    emotion = action = ""
                    speed = DEFAULT_SPEED
                elif tag == "表情" and value in EMOTIONS:
                    emotion = value
                elif tag == "动作" and value in ACTIONS and not action:
                    action = value
                elif tag == "语速" and re.fullmatch(r"\d+(?:\.\d+)?", value) and .5 <= float(value) <= 2:
                    speed = float(value)
                elif tag == "停顿" and re.fullmatch(r"\d+(?:\.\d+)?", value) and 0 <= float(value) <= 60:
                    cues.append(Cue("", cues[-1].emotion if cues else "默认", "", 1, line, float(value), card))
                else:
                    raise ValueError(f"第 {line} 行：标签无效或动作重复 {token}")
                continue
            for sentence in re.split(r"(?<=[。！？!?；;])(?=[^。！？!?；;])", token):
                offset = pos + len(sentence) - len(sentence.lstrip())
                pos += len(sentence)
                text = sentence.strip()
                if not text:
                    continue
                if reading and not fits(text):
                    raise ValueError(f"第 {line} 行：自定义读音只用于一屏，请把字幕分到 {LIMIT} 个汉字的宽度以内")
                mood, move = automatic(text)
                if count-last_auto < 2 or emotion:
                    move = ""
                if action or move:
                    last_auto = count
                for delta, part in split_clips(text, terms):
                    cues.append(Cue(part, emotion or mood, "" if delta else action or move,
                                    speed, line, card=card, offset=offset+delta,
                                    continuation=bool(delta), reading=reading,
                                    reading_offset=reading_offset))
                reading, reading_offset = "", -1
                count += 1
                action = ""
        if reading:
            raise ValueError(f"第 {line} 行：读音后缺少同一行的字幕")
    if action:
        raise ValueError(f"第 {line} 行：动作后缺少口播内容")
    if not count:
        raise ValueError("请输入口播内容")
    return cues
