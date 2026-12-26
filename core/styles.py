"""Text styles: bold, italic, underline, strikethrough, code.

The style of a block is a text as long as the block's own text: the style of each letter is one
digit. The digit is the sum of the styles (bold 1 + italic 2 = "3"). It also holds the letter's
color: 32 times the position of the color is added. When a text is split or joined, its style is
split or joined at the same place. A text without any style has an empty style text.
"""

import re
from collections.abc import Iterator
from functools import partial
from itertools import groupby

BOLD, ITALIC, UNDERLINE, STRIKE, CODE = 1, 2, 4, 8, 16
ALL = 32  # the sum of the styles is smaller than this
COLORS = ["", "gray", "brown", "orange", "yellow", "green", "blue", "purple", "pink", "red"]
COLORS += [color + "_back" for color in COLORS[1:]]
DIGITS = "0123456789abcdefghijklmnopqrstuv"  # 32 sums without a color, the rest for the colors
DIGITS += "".join(chr(0x100 + n) for n in range(ALL * (len(COLORS) - 1)))
# The longer one first
MARKS = [("**", BOLD), ("~~", STRIKE), ("~", STRIKE), ("*", ITALIC), ("`", CODE)]
INLINE = re.compile(
    r"\\(?P<plain>[\\*~`])"
    r"|`(?P<code>[^`]+)`"
    r"|\*\*(?=\S)(?P<bold>.+?)(?<=\S)\*\*(?!\*)"
    r"|~~(?=\S)(?P<strike>.+?)(?<=\S)~~"
    r"|\*(?=[^\s*])(?P<italic>.+?)(?<=[^\s*])\*",
    re.DOTALL,
)


def fill(text: str, styles: str) -> str:
    """Extends an empty style text to the length of the text."""
    return styles or "0" * len(text)


def clean(styles: str) -> str:
    return styles if styles.strip("0") else ""


def has_style(text: str, styles: str, start: int, end: int | None, style: int) -> bool:
    """Does every letter between start and end have this style?"""
    return all(DIGITS.index(digit) & style for digit in fill(text, styles)[start:end])


def change_style(text: str, styles: str, start: int, end: int, style: int, on: bool) -> str:
    """Gives the text between start and end the style (on) or removes it."""
    styles = fill(text, styles)
    values = [DIGITS.index(digit) for digit in styles[start:end]]
    values = [value | style if on else value & ~style for value in values]
    return clean(styles[:start] + "".join(DIGITS[value] for value in values) + styles[end:])


def change_color(text: str, styles: str, start: int, end: int, color: str) -> str:
    """Changes the color of the letters between start and end; their styles stay."""
    styles = fill(text, styles)
    values = [DIGITS.index(digit) % ALL + COLORS.index(color) * ALL for digit in styles[start:end]]
    return clean(styles[:start] + "".join(DIGITS[value] for value in values) + styles[end:])


def letter_color(styles: str, i: int) -> str:
    return COLORS[DIGITS.index(styles[i]) // ALL] if styles else ""


def follow_text(old: str, styles: str, new: str, cursor: int) -> str:
    """Adjusts the styles after the text changed from old to new.

    cursor is its position after the change.

    Inserted letters take the style of the letter to their left; letters typed over a selection
    take its style.
    """
    if not styles:
        return ""
    end = 0  # number of unchanged letters after the cursor
    while end < min(len(old), len(new) - cursor) and old[-1 - end] == new[-1 - end]:
        end += 1
    start = 0  # number of unchanged letters at the start
    while start < min(len(old), len(new)) - end and old[start] == new[start]:
        start += 1
    replaced = len(old) - end > start
    model = styles[start] if replaced else styles[start - 1] if start else "0"
    return clean(styles[:start] + model * (len(new) - start - end) + styles[len(old) - end :])


def runs(styles: str) -> Iterator[tuple[int, int, int]]:
    """The parts that have the same style: (start, end, style)."""
    start = 0
    for digit, group in groupby(styles):
        end = start + len(list(group))
        yield start, end, DIGITS.index(digit)
        start = end


def find_mark(text: str, cursor: int) -> tuple[int, str, int] | None:
    """The mark such as **bold** that was just closed left of the cursor: (start, mark, style)."""
    for mark, style in MARKS:
        close = cursor - len(mark)
        if text[:cursor].endswith(mark):
            start = text.rfind(mark, 0, max(close, 0))
            inside = text[start + len(mark) : close]
            if (
                start >= 0
                and inside
                and inside == inside.strip()
                and text[start - 1 : start] != mark[0]
                and inside[0] != mark[0]
            ):
                return start, mark, style
    return None


def to_inline(text: str, styles: str) -> str:
    """Converts styled text to Markdown.

    Underline and color do not exist in Markdown and are skipped.
    """
    styles = change_color(text, styles, 0, len(text), "")
    for style in (BOLD, ITALIC, STRIKE):
        styles = trim_spaces(text, styles, style)
    # Markdown cannot write some styles next to each other; then italic is dropped first, then
    # strikethrough.
    for dropped in (UNDERLINE, UNDERLINE | ITALIC, UNDERLINE | ITALIC | STRIKE):
        kept = change_style(text, styles, 0, len(text), dropped, False)
        # Letters such as * are protected with \ only when they would be read as a style
        for escape in (False, True):
            result = add_marks(text, kept, escape)
            if from_inline(result) == (text, kept):
                return result
    return re.sub(r"([\\*~`])", r"\\\1", text)


def trim_spaces(text: str, styles: str, style: int) -> str:
    """Removes the style from the spaces at both ends of a styled part.

    In Markdown "**a **" is not bold.
    """
    for order, neighbor in ((range(len(text)), -1), (reversed(range(len(text))), 1)):
        for i in order:
            beside = i + neighbor
            outside = not 0 <= beside < len(text) or not has_style(
                text, styles, beside, beside + 1, style
            )
            if text[i].isspace() and outside:
                styles = change_style(text, styles, i, i + 1, style, False)
    return styles


def style_length(parts: list[tuple[int, int, int]], style: int) -> int:
    """For how many of the parts the style continues.

    The longest opens outermost, code is always innermost.
    """
    following = [bool(value & style) for _, _, value in parts] + [False]
    return -1 if style == CODE else following.index(False)


def add_marks(text: str, styles: str, escape: bool) -> str:
    marks = {BOLD: "**", ITALIC: "*", STRIKE: "~~", CODE: "`"}
    parts = list(runs(fill(text, styles)))
    result = ""
    active: list[int] = []  # open styles, from the outside in
    for n, (start, end, value) in enumerate(parts):
        new = [style for style in marks if value & style and style not in active]
        while active and (
            any(not value & style for style in active) or (new and active[-1] == CODE)
        ):
            style = active.pop()
            result += marks[style]
            if value & style:
                new.append(style)
        for style in sorted(new, key=partial(style_length, parts[n:]), reverse=True):
            active.append(style)
            result += marks[style]
        part = text[start:end]
        result += part if value & CODE or not escape else re.sub(r"([\\*~`])", r"\\\1", part)
    return result + "".join(marks[style] for style in reversed(active))


def from_inline(line: str) -> tuple[str, str]:
    """Converts a line of Markdown to a (text, styles) pair."""
    text, styles = read_inline(line, 0)
    return text, clean(styles)


def read_inline(line: str, outer: int) -> tuple[str, str]:
    text = styles = ""
    place = 0
    for match in INLINE.finditer(line):
        before = line[place : match.start()]
        kind = match.lastgroup or ""
        inside = match[kind]
        if kind in ("plain", "code"):
            value = outer | CODE if kind == "code" else outer
            inner, inner_styles = inside, DIGITS[value] * len(inside)
        else:
            inner, inner_styles = read_inline(
                inside, outer | {"bold": BOLD, "strike": STRIKE, "italic": ITALIC}[kind]
            )
        text += before + inner
        styles += DIGITS[outer] * len(before) + inner_styles
        place = match.end()
    rest = line[place:]
    return text + rest, styles + DIGITS[outer] * len(rest)
