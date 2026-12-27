"""One speech clip per screen. Prefer clause boundaries over character counts."""

LIMIT = 14
CLOSING = "，。！？；：、…,.!?;:）》」』”’%％"
OPENING = "（《「『“‘("
BREAKS = ("但是", "所以", "因为", "如果", "我们", "他们", "它们", "以及", "是否",
          "有没有", "又或者", "乃至", "一个", "如何", "帮助", "并且", "也不", "没有", "依然", "遵守", "不得", "相当", "能够", "应该", "还会", "到底", "可以", "完成", "确保", "自始至终", "协助", "维护", "危害", "人道主义", "相反", "依旧", "只占", "发现", "成为")


def penalty(text, pos):
    left, right = text[pos-1], text[pos]
    if right in CLOSING or left in OPENING:
        return 200
    if left in "，；：,;:、":
        return 0
    if left.isspace() or right.isspace():
        return 0
    if left.isascii() != right.isascii():
        return 5
    if text.startswith(BREAKS, pos):
        return 3
    if left in "的了是中时后和与":
        return 6
    if left.isascii() and right.isascii() and not right.isspace():
        return 100
    if left.isdigit() and (right.isdigit() or right in "万亿千元人年"):
        return 100
    return 12


def split_clips(text):
    """Yield source offsets, preserving whitespace for editor replacements."""
    if len(text) <= LIMIT:
        yield 0, text
        return
    # Score the whole sentence so a good early break cannot strand a tiny tail.
    size = len(text)
    costs = [float("inf")] * size + [0]
    cuts = [0] * size
    for start in range(size - 1, -1, -1):
        for end in range(start + 1, min(size, start + LIMIT) + 1):
            length = end - start
            boundary = penalty(text, end) if end < size else 0
            cost = costs[end] + 10 + boundary + (length-10)**2 / 4
            if cost < costs[start]:
                costs[start], cuts[start] = cost, end
    start = 0
    while start < size:
        end = cuts[start]
        part = text[start:end]
        if part.strip():
            yield start + len(part) - len(part.lstrip()), part.strip()
        start = end
