"""Parse line-oriented Mandarin scripts before loading any models."""
from dataclasses import dataclass
import re

from subtitles import split_clips

EMOTIONS = "默认 微笑 开心 认真 疑惑 惊讶 思考 无语 无奈 生气 得意 坏笑".split()
ACTIONS = "点头 摇头 歪头 挥手 摊手 指向上方 看向上方 抖耳朵".split()


@dataclass(frozen=True)
class Card:
    kind: str
    value: str
    line: int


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
    cues = []
    card = None
    emotion = action = ""
    speed = 1.0
    last_auto = -2
    count = 0
    cursor = 0
    for line, raw in enumerate(source.splitlines(keepends=True), 1):
        for token in re.findall(r"\[(?:[^\[\]]|\[[^\[\]]*\])*\]|[\[\]]|[^\[\]]+", raw):
            pos = cursor
            cursor += len(token)
            if token.startswith(("[", "]")):
                tag, _, value = re.sub("[：:]", ":", token[1:-1], count=1).partition(":")
                value = value.strip()
                if tag in {"图片", "公式", "关键词", "代码"} and value:
                    card = Card(tag, value, line)
                elif token == "[清屏]":
                    card = None
                elif token == "[重置]":
                    card = None
                    emotion = action = ""
                    speed = 1.0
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
                mood, move = automatic(text)
                if count-last_auto < 2 or emotion:
                    move = ""
                if action or move:
                    last_auto = count
                for delta, part in split_clips(text):
                    cues.append(Cue(part, emotion or mood, "" if delta else action or move,
                                    speed, line, card=card, offset=offset+delta,
                                    continuation=bool(delta)))
                count += 1
                action = ""
    if action:
        raise ValueError(f"第 {line} 行：动作后缺少口播内容")
    if not count:
        raise ValueError("请输入口播内容")
    return cues
