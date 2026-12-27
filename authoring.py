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
            gap = "零" if low < base // 10 else ""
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


def spoken(text: str) -> str:
    text = re.sub(r"(?<![a-zA-Z0-9_])Jingzhe(?![a-zA-Z0-9_])", "惊蛰", text, flags=re.I)
    text = re.sub(r"(?<=[%％]) *[-–—~～] *(?=[0-9]+(?:\.[0-9]+)?[%％])", "到", text)
    text = PERCENT.sub(percentage, text)
    return re.sub(r"(?<![0-9.])[12][0-9]{3}(?=年)", lambda m: m[0].translate(TRANSLATION), text)


def review(cues, target=0):
    seconds = 0.
    warnings = []
    previous = ""
    for i, cue in enumerate(cues):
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
    if target and abs(target-seconds) > target * .2:
        warnings.append(f"与目标 {target} 秒相差超过 20%，可调整篇幅或停顿。")
    return round(seconds, 1), list(dict.fromkeys(warnings))
