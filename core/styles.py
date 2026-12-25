"""Yazı biçimleri: kalın, italik, altı çizili, üstü çizili, kod.

Bir bloğun biçimi, yazısıyla aynı uzunlukta bir metindir: her harfin biçimi bir rakamdır.
Rakam, biçimlerin toplamıdır (kalın 1 + italik 2 = "3"). Yazı bölünüp birleşince biçim de
aynı yerden bölünür. Hiç biçim yoksa boş metin tutulur.
"""
import re
from itertools import groupby

BOLD, ITALIC, UNDERLINE, STRIKE, CODE = 1, 2, 4, 8, 16
DIGITS = "0123456789abcdefghijklmnopqrstuv"    # toplam en çok 31
MARKS = [("**", BOLD), ("~~", STRIKE), ("~", STRIKE), ("*", ITALIC), ("`", CODE)]    # uzun olan önce
INLINE = re.compile(
    r"\\(?P<plain>[\\*~`])"
    r"|`(?P<code>[^`]+)`"
    r"|\*\*(?=\S)(?P<bold>.+?)(?<=\S)\*\*(?!\*)"
    r"|~~(?=\S)(?P<strike>.+?)(?<=\S)~~"
    r"|\*(?=[^\s*])(?P<italic>.+?)(?<=[^\s*])\*", re.DOTALL)


def fill(text, styles):
    """Boş biçimi yazının uzunluğuna tamamlar."""
    return styles or "0" * len(text)


def clean(styles):
    return styles if styles.strip("0") else ""


def has_style(text, styles, start, end, style):
    """start-end arasındaki her harfte bu biçim var mı?"""
    return all(DIGITS.index(digit) & style for digit in fill(text, styles)[start:end])


def change_style(text, styles, start, end, style, on):
    """start-end arasına biçimi verir (on) ya da oradan kaldırır."""
    styles = fill(text, styles)
    values = [DIGITS.index(digit) for digit in styles[start:end]]
    values = [value | style if on else value & ~style for value in values]
    return clean(styles[:start] + "".join(DIGITS[value] for value in values) + styles[end:])


def follow_text(old, styles, new):
    """Yazı old iken new olduysa biçimi uydurur; araya yazılanlar solundaki harfin biçimini alır."""
    if not styles:
        return ""
    shorter = min(len(old), len(new))
    start = 0
    while start < shorter and old[start] == new[start]:
        start += 1
    end = 0
    while end < shorter - start and old[-1 - end] == new[-1 - end]:
        end += 1
    left = styles[start - 1] if start else "0"
    return clean(styles[:start] + left * (len(new) - start - end) + styles[len(old) - end:])


def runs(styles):
    """Aynı biçimdeki parçalar: (başlangıç, bitiş, biçim)."""
    start = 0
    for digit, group in groupby(styles):
        end = start + len(list(group))
        yield start, end, DIGITS.index(digit)
        start = end


def find_mark(text, cursor):
    """İmlecin solunda yeni kapanan **kalın** gibi bir işaret varsa (başlangıç, işaret, biçim)."""
    for mark, style in MARKS:
        close = cursor - len(mark)
        if text[:cursor].endswith(mark):
            start = text.rfind(mark, 0, max(close, 0))
            inside = text[start + len(mark):close]
            if start >= 0 and inside and inside == inside.strip() and text[start - 1:start] != mark[0] and inside[0] != mark[0]:
                return start, mark, style
    return None


def to_inline(text, styles):
    """Biçimli yazıyı Markdown'a çevirir. Altı çizili Markdown'da yoktur, atlanır."""
    styles = clean("".join(DIGITS[DIGITS.index(digit) & ~UNDERLINE] for digit in styles))
    escaped = re.sub(r"([\\*~`])", r"\\\1", text)
    # Yazıdaki * gibi harfler yalnızca biçim sanılacaksa \ ile korunur. İç içe geçip
    # Markdown'da yazılamayan biçimler bırakılır; yazı hiçbir durumda bozulmaz.
    for result in (add_marks(text, styles, False), add_marks(text, styles, True)):
        if from_inline(result) == (text, styles):
            return result
    return escaped


def add_marks(text, styles, escape):
    result = ""
    for start, end, value in runs(fill(text, styles)):
        part = text[start:end]
        if escape and not value & CODE:
            part = re.sub(r"([\\*~`])", r"\\\1", part)
        for mark, style in (("`", CODE), ("*", ITALIC), ("~~", STRIKE), ("**", BOLD)):
            if value & style:
                part = mark + part + mark
        result += part
    return result


def from_inline(line):
    """Markdown satırını (yazı, biçim) çiftine çevirir."""
    text, styles = read_inline(line, 0)
    return text, clean(styles)


def read_inline(line, outer):
    text = styles = ""
    place = 0
    for match in INLINE.finditer(line):
        before = line[place:match.start()]
        kind, inside = match.lastgroup, match[match.lastgroup]
        if kind in ("plain", "code"):
            value = outer | CODE if kind == "code" else outer
            inner, inner_styles = inside, DIGITS[value] * len(inside)
        else:
            inner, inner_styles = read_inline(inside, outer | {"bold": BOLD, "strike": STRIKE, "italic": ITALIC}[kind])
        text += before + inner
        styles += DIGITS[outer] * len(before) + inner_styles
        place = match.end()
    rest = line[place:]
    return text + rest, styles + DIGITS[outer] * len(rest)
