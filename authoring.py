"""Local speech normalization and advisory script checks."""
import re

DIGITS = "零一二三四五六七八九"
TRANSLATION = str.maketrans("0123456789", DIGITS)
PERCENT = re.compile(r"(?<![0-9.])([+−-]?)([0-9]{1,3}(?:,[0-9]{3})+|[0-9]+)(?:\.([0-9]+))? *[%％]")


def integer(n: int) -> str:
    if n < 10:
        return DIGITS[n]
    for base, unit in ((10**8, "亿"), (10000, "万"), (1000, "千"), (100, "百"), (10, "十")):
        if n >= base:
            high, low = divmod(n, base)
            prefix = "" if base == 10 and high == 1 else integer(high)
            if not low:
                return prefix + unit
            gap = "零" if low < base // 10 or (base >= 10000 and high % 10 == 0) else ""
            if 10 <= low < 20:
                gap += "一"
            return prefix + unit + gap + integer(low)


def percentage(match: re.Match) -> str:
    sign, whole, fraction = match.groups()
    whole = whole.replace(",", "")
    if len(whole) > 12:
        return match.group()
    prefix = {"": "", "+": "正", "-": "负", "−": "负"}[sign]
    decimal = "点" + fraction.translate(TRANSLATION) if fraction else ""
    return prefix + "百分之" + integer(int(whole)) + decimal


def grouped_quantity(match: re.Match) -> str:
    whole = match["whole"].replace(",", "")
    if len(whole) > 12:
        return match[0]
    fraction = match["fraction"]
    sign = {"": "", "-": "负", "+": "正", "−": "负"}[match["sign"]]
    return sign + integer(int(whole)) + ("点" + fraction.translate(TRANSLATION) if fraction else "")


def spoken(text: str) -> str:
    text = re.sub(r"(?<![a-zA-Z0-9_])Jingzhe(?![a-zA-Z0-9_])", "惊蛰", text, flags=re.I)
    text = re.sub(r"(?<=[%％]) *[-–—~～] *(?=[0-9]+(?:\.[0-9]+)?[%％])", "到", text)
    text = PERCENT.sub(percentage, text)
    text = re.sub(r"(?<![A-Za-z0-9_.,])(?P<sign>[+−-]?)(?P<whole>[1-9][0-9]{0,2}(?:,[0-9]{3})+)"
                  r"(?:\.(?P<fraction>[0-9]+))?(?![0-9]|[.,][0-9]|[%％])", grouped_quantity, text)
    return re.sub(r"(?<![0-9.])[12][0-9]{3}(?=年)", lambda m: m[0].translate(TRANSLATION), text)


def review(cues, target=0):
    seconds = 0.
    warnings = []
    previous = ""
    card_start = 0.0
    for i, cue in enumerate(cues):
        if not i or cue.card != cues[i-1].card:
            card_start = seconds
        if not cue.text:
            seconds += cue.pause
            continue
        words = cue.reading or spoken(cue.text)
        seconds += len(re.findall(r"\w", words)) / (4 * cue.speed)
        if i == len(cues)-1:
            seconds += .6
        elif cues[i+1].text:
            seconds += .05 if cues[i+1].continuation else .18
        if previous == cue.text:
            warnings.append(f"第 {cue.line} 行与前一句重复，请确认。")
        if re.search(r"https?://|www\.|[%％]|[=<>]|TODO|待核实|待补充", words, re.I):
            warnings.append(f"第 {cue.line} 行可能有未处理的符号、链接或占位内容。")
        previous = cue.text
        if (cue.card and cue.card.kind in ("关键词", "列表", "对比") and seconds-card_start > 20):
            warnings.append(f"第 {cue.card.line} 行的{cue.card.kind}卡预计超过 20 秒，请检查是否需要 [清屏]。")
    if seconds >= 60 and not any(c.action for c in cues):
        warnings.append("长稿没有动作，可在提问或转折处安排一次歪头或点头。")
    if target and abs(target-seconds) > target * .2:
        warnings.append(f"与目标 {target} 秒相差超过 20%，可调整篇幅或停顿。")
    return round(seconds, 1), list(dict.fromkeys(warnings))
