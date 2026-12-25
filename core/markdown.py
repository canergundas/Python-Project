"""Blokları Markdown metnine, Markdown metnini bloklara çevirir."""
import re

from core.document import LIST_TYPES, Block, Document
from core.styles import from_inline, to_inline

CALLOUT = "💡 "
# Sıra önemli: "- [ ] " kalıbı "- " kalıbından önce denenmeli.
LINE_TYPES = [
    (r"(-{3,}|\*{3,})\s*()$", "divider"),
    (r"(### )(.*)", "h3"),
    (r"(## )(.*)", "h2"),
    (r"(# )(.*)", "h1"),
    (r"([-*+] \[[ xX]\] )(.*)", "todo"),
    (r"([-*+•] )(.*)", "bullet"),
    (r"(\d+[.)] )(.*)", "number"),
    (r"(> ?)(.*)", "quote"),
    (r"(`{3,})(.*)", "code"),
]


def to_markdown(title, blocks):
    return "# " + title + "\n" + ("\n" + blocks_to_markdown(blocks) if blocks else "")


def blocks_to_markdown(blocks):
    document = Document(blocks)
    result = ""
    previous = None
    parents = []    # iç içe olduğumuz listelerin girintileri
    for i, block in enumerate(blocks):
        while parents and parents[-1] >= block.indent:
            parents.pop()
        # Listeler bitişik, diğer bloklar boş satırla ayrılır.
        together = previous in LIST_TYPES and block.type in LIST_TYPES and (block.type == previous or parents)
        if i and not together:
            result += "\n"
        margin = "    " * len(parents)
        result += margin + to_line(block, document.number(i)).replace("\n", "\n" + margin) + "\n"
        if block.type in LIST_TYPES:
            parents.append(block.indent)
        previous = block.type
    return result


def to_line(block, number):
    if block.type == "code":
        fence = "```"
        while fence in block.text:    # kodun içinde ``` varsa daha uzun çit gerekir
            fence += "`"
        return f"{fence}\n{block.text}\n{fence}"
    if block.type == "divider":
        return "---"
    if block.type == "page":
        return f"[[{block.text}]]"
    text = to_inline(block.text, block.styles)
    if block.type in ("quote", "callout"):
        text = CALLOUT + text if block.type == "callout" else text
        return "> " + text.replace("\n", "\n> ")
    if block.type == "text":    # "# " ile başlayan düz yazı başlık sanılmasın
        return "\\" + text if looks_special(text) else text
    prefix = {
        "h1": "# ",
        "h2": "## ",
        "h3": "### ",
        "number": f"{number}. ",
        "todo": "- [x] " if block.checked else "- [ ] ",
    }.get(block.type, "- ")    # bullet ve toggle
    return prefix + text


def from_markdown(text):
    blocks = []
    parents = []         # iç içe olduğumuz listelerin satır başı boşlukları
    fence = None         # açık kod bloğunun çiti
    after_blank = True
    for line in text.replace("\r\n", "\n").split("\n"):
        margin = line[:len(line) - len(line.lstrip())]
        space = len(margin.expandtabs(4))
        content = line.strip()
        if fence:
            if content == fence:
                fence = None
            else:
                code = blocks[-1]
                line = line.removeprefix(code_margin)
                code.text = line if code.text is None else code.text + "\n" + line
            continue
        if not content:
            after_blank = True
            continue
        while parents and parents[-1] >= space:
            parents.pop()
        block = read_line(line.lstrip())
        if block.type == "code":
            fence = re.match("`+", content).group()
            code_margin = margin
            block.text = None    # henüz satır eklenmedi
        block.indent = len(parents)
        if block.type == "quote" and not after_blank and blocks and blocks[-1].type in ("quote", "callout"):
            blocks[-1].text += "\n" + block.text
            continue
        if block.type == "quote" and block.text.startswith(CALLOUT):
            block.type = "callout"
            block.text = block.text[len(CALLOUT):]
        if block.type in LIST_TYPES:
            parents.append(space)
        blocks.append(block)
        after_blank = False
    for block in blocks:
        block.text = block.text or ""
        if block.type != "code":
            block.text, block.styles = from_inline(block.text)
    document = Document(blocks)
    document.fix_indents()
    return document.blocks


def looks_special(line):
    """Düz yazı, Markdown işareti sanılacak biçimde mi başlıyor? (başına \\ konmuş olsa bile)"""
    line = line.lstrip("\\")
    return any(re.fullmatch(pattern, line, re.DOTALL) for pattern, type in LINE_TYPES)


def read_line(line):
    for pattern, type in LINE_TYPES:
        match = re.fullmatch(pattern, line, re.DOTALL)
        if match:
            return Block(type, match[2], checked=type == "todo" and "x" in match[1].lower())
    return Block("text", line[1:] if line.startswith("\\") and looks_special(line) else line)
