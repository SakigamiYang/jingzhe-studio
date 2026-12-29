"""One speech clip per screen. Prefer clause boundaries over character counts."""

import re

LIMIT = 14

# Keep quantities intact when they fit on a single screen.
QUANTITY = re.compile(
    r"(?:[0-9]{2,4}年)?[0-9]{1,2}月[0-9]{1,2}日"
    r"|[0-9]{1,2}时[0-9]{1,2}分(?:[0-9]{1,2}秒)?"
    r"|(?:[+-]?(?:[0-9]{1,3}(?:,[0-9]{3})+|[0-9]+)(?:\.[0-9]+)?[千万亿]?"
    r"|[零〇一二两三四五六七八九十百千万亿]+)"
    r"(?:多|余)?[万亿]?(?:个|项|行|年|月|日|时|分|秒|元|人|次|倍|[%％]| *(?:[KMGT]i?B|GHz|MHz|ms)(?![A-Za-z]))?"
)
CLOSING = "，。！？；：、…,.!?;:）》」』”’%％"
OPENING = "（《「『“‘("
BREAKS = ("但是", "所以", "因为", "如果", "我们", "他们", "它们", "以及", "是否",
          "有没有", "又或者", "乃至", "一个", "如何", "帮助", "并且", "也不", "没有", "依然", "遵守", "不得", "相当", "能够", "应该", "还会", "到底", "可以", "完成", "确保", "自始至终", "协助", "维护", "危害", "人道主义", "相反", "依旧", "只占", "发现", "成为")


# English identifiers, hyphenated product names and short mathematical names.
IDENTIFIER = re.compile(r"[A-Za-z][A-Za-z0-9_]*(?:[-.][A-Za-z0-9_]+)*(?:\([a-zA-Z0-9]+\))?")
TERM_TAG = re.compile(r"\[(术语|关键词|列表|对比|来源)[:：]([^\[\]\r\n]+)\]")
QUOTED = re.compile(r"“([^”\n]{2,14})”|《([^》\n]{2,14})》|「([^」\n]{2,14})」")


def draft_terms(source: str) -> set[str]:
    """Collect display terms from this script only, including later cards."""
    terms = set()
    for kind, value in TERM_TAG.findall(source):
        parts = value.split("|")
        if kind == "对比":
            parts = parts[::2]
        elif kind == "来源":
            parts = parts[:1]
        for part in parts:
            terms.add(part.strip())
            # A bilingual label can be longer than a screen, e.g. Lean paranoid内核.
            terms.update(re.findall(r"[A-Za-z][A-Za-z0-9._-]*(?: +[A-Za-z][A-Za-z0-9._-]*)+", part))
    for match in QUOTED.finditer(source):
        terms.add(match[0][1:-1].strip())
    return {term for term in terms if 2 <= len(term) <= LIMIT}


def protected_cuts(text: str, terms: set[str]) -> set[int]:
    """Bound matching by the caption width, independent of dictionary size."""
    cuts = set()
    for pattern in (QUANTITY, IDENTIFIER):
        for match in pattern.finditer(text):
            if len(match[0]) <= LIMIT:
                cuts.update(range(match.start()+1, match.end()))
    if terms:
        for i in range(len(text)):
            for j in range(min(i+LIMIT, len(text)), i+1, -1):
                if text[i:j] in terms:
                    cuts.update(range(i+1, j))
                    break
    return cuts


def penalty(text, pos):
    left, right = text[pos-1], text[pos]
    if right in CLOSING or left in OPENING:
        return 200
    if left in "，；：,;:、":
        return 0
    if left.isspace() or right.isspace():
        return 0
    if left in "和与或把将":
        return 20
    if text.startswith(("称为", "分为", "之间", "中的"), pos):
        return 4
    if left.isascii() != right.isascii():
        return 5
    if text.startswith(BREAKS, pos):
        return 3
    if left in "的了是中时后为":
        return 6
    if left.isascii() and right.isascii() and not right.isspace():
        return 100
    if left.isdigit() and (right.isdigit() or right in "万亿千元人年"):
        return 100
    return 12


def split_clips(text, terms=None):
    """Yield source offsets, preserving whitespace for editor replacements."""
    if len(text) <= LIMIT:
        yield 0, text
        return
    # Score the whole sentence so a good early break cannot strand a tiny tail.
    size = len(text)
    protected = protected_cuts(text, terms or set())
    last_word = len(text.rstrip(CLOSING))
    costs = [float("inf")] * size + [0]
    cuts = [0] * size
    for start in range(size - 1, -1, -1):
        for end in range(start + 1, min(size, start + LIMIT) + 1):
            length = end - start
            boundary = penalty(text, end) if end < size else 0
            if last_word <= end < size and last_word > 0:
                boundary += 2000
            if end in protected:
                boundary += 1000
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
