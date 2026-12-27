"""Small single-series charts shared by the editor and video renderer."""
import csv
from html import escape
from io import StringIO
import re

KINDS = ("柱状图", "折线图")
NUMBER = re.compile(r"[+-]?(?:[0-9]+|[0-9]{1,3}(?:,[0-9]{3})+)(?:\.[0-9]+)?[%％]?")


def field(text, limit, name):
    text = text.strip()
    if not text or len(text) > limit or re.search(r"[\[\]|:\x00-\x1f]", text):
        raise ValueError(f"{name}需为 1–{limit} 字，不含半角冒号、方括号或竖线")
    return text


def table(raw, title="", unit="", header=None):
    """Convert spreadsheet clipboard text to a self-contained tag payload."""
    separator = "\t" if "\t" in raw else ","
    try:
        rows = [[v.strip() for v in row] for row in
                csv.reader(StringIO(raw.strip("\r\n")), delimiter=separator, strict=True) if row]
    except csv.Error as exc:
        raise ValueError("表格引号格式错误") from exc
    if not rows or any(len(row) != 2 for row in rows):
        raise ValueError("请粘贴两列数据，用制表符或英文逗号分隔")
    first = rows[0][1]
    if header or (header is None and first and not re.search(r"[0-9]", first)
                  and first.lower() not in ("nan", "inf", "null", "n/a", "na", "-")):
        title = title.strip() or rows[0][1]
        rows.pop(0)
    if not 2 <= len(rows) <= 6:
        raise ValueError("一张图请提供 2–6 行数据，不含表头")
    title = field(title.strip() or "数据对比", 14, "标题")
    unit = field(unit, 5, "单位") if unit.strip() else ""
    points = []
    labels = set()
    percentages = set()
    for label, raw_value in rows:
        label = field(label, 6, "类别")
        if label in labels:
            raise ValueError(f"类别重复：{label}")
        labels.add(label)
        if not NUMBER.fullmatch(raw_value):
            raise ValueError(f"请检查「{label}」的数值，单位请单独填写")
        percentages.add(raw_value.endswith(("%", "％")))
        value = raw_value.replace(",", "").rstrip("%％")
        if len(value) > 8:
            raise ValueError("数值最多 8 位（含符号和小数点），请换算单位")
        points.append(f"{label}:{value}")
    if len(percentages) > 1 or (True in percentages and unit not in ("", "%", "％")):
        raise ValueError("百分数与其他单位不能混用")
    return "|".join([title, "%" if True in percentages else unit, *points])


def decode(payload):
    parts = payload.split("|")
    if len(parts) < 4:
        raise ValueError("请填写标题、单位及至少两组数据")
    rows = [item.split(":") for item in parts[2:]]
    if any(len(row) != 2 for row in rows):
        raise ValueError("数据格式应为 类别:数值")
    buf = StringIO()
    csv.writer(buf, delimiter="\t").writerows(rows)
    normalized = table(buf.getvalue(), parts[0], parts[1], header=False).split("|")
    return normalized[0], normalized[1], [item.split(":") for item in normalized[2:]]


def svg(kind, payload):
    title, unit, rows = decode(payload)
    values = [float(value) for _, value in rows]
    low, high = min(0, *values), max(0, *values)
    step = 732 / len(rows)
    def y(v):
        return 267 - 165 * (v-low) / (high-low or 1)

    out = ['<svg xmlns="http://www.w3.org/2000/svg" width="750" height="350" viewBox="0 0 750 350">'
           '<rect width="750" height="350" rx="20" fill="#fffdf6"/>'
           '<g font-family="PingFang SC,sans-serif" font-weight="600" text-anchor="middle" fill="#422512">']

    def text(x, top, value, size, width, role="label"):
        units = sum(.65 if c.isascii() else 1 for c in value)
        fit = f' textLength="{width}" lengthAdjust="spacingAndGlyphs"' if size*units > width else ""
        out.append(f'<text class="{role}" x="{x}" y="{top}" font-size="{size}"{fit}>{escape(value)}</text>')

    text(375, 42, title + (f"（{unit}）" if unit else ""), 40, 730)
    for h in (102, 184, 267):
        out.append(f'<path d="M10 {h}H740" stroke="#e9ddca" stroke-width="2" stroke-dasharray="7 7"/>')
    base = y(0)
    out.append(f'<path d="M10 {base}H740" stroke="#927960" stroke-width="3"/>')
    coords = [(9 + (i+.5)*step, y(v)) for i, v in enumerate(values)]
    if kind == "折线图":
        points = " ".join(f"{x},{h}" for x, h in coords)
        out.append(f'<polyline points="{points}" fill="none" stroke="#25796e" stroke-width="8"/>')
    for (x, h), (label, value) in zip(coords, rows):
        if kind == "柱状图":
            width = min(100, step*.57)
            color = "#d77a38" if h > base else "#31877b"
            out.append(f'<rect class="bar" data-base="{base}" x="{x-width/2}" y="{min(h,base)}" width="{width}" '
                       f'height="{abs(h-base)}" rx="8" fill="{color}"/>')
        else:
            out.append(f'<circle cx="{x}" cy="{h}" r="11" fill="#e89c43" stroke="#fffdf6" stroke-width="4"/>')
        text(x, h+33 if h > base else h-15, value, 32, int(step-8), "number")
        text(x, 340, label, 32, int(step-8))
    return "".join(out) + "</g></svg>"
