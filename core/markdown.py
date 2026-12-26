"""Converts blocks to Markdown text and Markdown text to blocks."""

import re

from core.document import LIST_TYPES, Block, Document
from core.emojis import is_emoji
from core.styles import from_inline, to_inline
from core.table import cells, to_text

CALLOUT = "💡"  # the callout's icon, unless it was changed
# The order matters: the "- [ ] " pattern must be tried before "- ".
LINE_TYPES = [
    (r"(!\[)(.*)\]\(images/([0-9a-f]{64}\.\w+)\)", "image"),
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
TABLE_LINE = r"\|(\s*:?-+:?\s*\|)+"  # the |---|---| below the header of a table


def to_markdown(title: str, blocks: list[Block]) -> str:
    return "# " + title + "\n" + ("\n" + blocks_to_markdown(blocks) if blocks else "")


def blocks_to_markdown(blocks: list[Block]) -> str:
    document = Document(blocks)
    result = ""
    previous = None
    parents = []  # indents of the lists we are inside
    for i, block in enumerate(blocks):
        while parents and parents[-1] >= block.indent:
            parents.pop()
        # List items follow each other directly, other blocks are separated by an empty line.
        together = (
            previous in LIST_TYPES
            and block.type in LIST_TYPES
            and (block.type == previous or parents)
        )
        if i and not together:
            result += "\n"
        margin = "    " * len(parents)
        result += margin + to_line(block, document.number(i)).replace("\n", "\n" + margin) + "\n"
        if block.type in LIST_TYPES:
            parents.append(block.indent)
        previous = block.type
    return result


def to_line(block: Block, number: int) -> str:
    if block.type == "code":
        fence = "```"
        while fence in block.text:  # code that contains ``` needs a longer fence
            fence += "`"
        return f"{fence}\n{block.text}\n{fence}"
    if block.type == "divider":
        return "---"
    if block.type == "page":
        return f"[[{block.text}]]"
    if block.type == "image":
        return f"![{block.text}](images/{block.image})"
    if block.type == "table":
        rows = [[cell.replace("|", "\\|") for cell in row] for row in cells(block.text)]
        # In Markdown the first row is the header, with a line below it
        rows.insert(1, ["---"] * len(rows[0]))
        return "\n".join("| " + " | ".join(row) + " |" for row in rows)
    text = to_inline(block.text, block.styles)
    if block.type in ("quote", "callout"):
        text = f"{block.icon or CALLOUT} {text}" if block.type == "callout" else text
        return "> " + text.replace("\n", "\n> ")
    if block.type == "text":  # plain text that starts with "# " must not be read as a heading
        return "\\" + text if looks_special(text) else text
    prefix = {
        "h1": "# ",
        "h2": "## ",
        "h3": "### ",
        "number": f"{number}. ",
        "todo": "- [x] " if block.checked else "- [ ] ",
    }.get(block.type, "- ")  # bullet and toggle
    return prefix + text


def from_markdown(text: str) -> list[Block]:
    blocks: list[Block] = []
    parents: list[int] = []  # leading spaces of the lists we are inside
    fence = None  # the fence of the open code block
    code_margin = ""  # the spaces before that fence
    after_blank = True
    skip = False
    lines = text.replace("\r\n", "\n").split("\n")
    for line, below in zip(lines, lines[1:] + [""]):
        margin = line[: len(line) - len(line.lstrip())]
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
        if is_table_row(content):
            in_table = blocks and blocks[-1].type == "table" and not after_blank
            if not in_table and re.fullmatch(TABLE_LINE, below.strip()):
                blocks.append(
                    Block(
                        "table", to_text([read_cells(content)]), indent=len(parents), header=True
                    )
                )
                after_blank = False
                skip = True  # the next line is the line below the header
                continue
            if in_table:
                if not skip:
                    blocks[-1].text = to_text(cells(blocks[-1].text) + [read_cells(content)])
                skip = False
                continue
        block = read_line(line.lstrip())
        if block.type == "code":
            fence = re.match("`+", content).group()
            code_margin = margin
            block.text = None  # no line added yet
        block.indent = len(parents)
        if (
            block.type == "quote"
            and not after_blank
            and blocks
            and blocks[-1].type in ("quote", "callout")
        ):
            blocks[-1].text += "\n" + block.text
            continue
        icon, _, rest = (block.text or "").partition(" ")
        if block.type == "quote" and is_emoji(icon):  # "> 💡 text"
            block.type, block.text = "callout", rest
            block.icon = "" if icon == CALLOUT else icon
        if block.type in LIST_TYPES:
            parents.append(space)
        blocks.append(block)
        after_blank = False
    for block in blocks:
        block.text = block.text or ""
        if block.type not in ("code", "table", "image"):
            block.text, block.styles = from_inline(block.text)
    document = Document(blocks)
    document.fix_indents()
    return document.blocks


def is_table_row(line: str) -> bool:
    return len(line) > 1 and line[0] == line[-1] == "|"


def read_cells(line: str) -> list[str]:
    """ "| a | b |" -> ["a", "b"]; a \\| inside a cell is not a separator."""
    return [cell.strip().replace("\\|", "|") for cell in re.split(r"(?<!\\)\|", line[1:-1])]


def looks_special(line: str) -> bool:
    """Does plain text start like a Markdown mark? (even with a \\ in front of it)"""
    line = line.lstrip("\\")
    return any(re.fullmatch(pattern, line, re.DOTALL) for pattern, block_type in LINE_TYPES)


def read_line(line: str) -> Block:
    for pattern, block_type in LINE_TYPES:
        match = re.fullmatch(pattern, line, re.DOTALL)
        if match:
            return Block(
                block_type,
                match[2],
                checked=block_type == "todo" and "x" in match[1].lower(),
                image=match[3] if block_type == "image" else "",
            )
    return Block("text", line[1:] if line.startswith("\\") and looks_special(line) else line)
