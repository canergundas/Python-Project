"""The blocks of a page and the operations on them. Knows nothing about the interface.

Nesting is kept in a flat list: the children of a block are the blocks right after it
that have a larger indent.
"""

import json
from dataclasses import dataclass, replace
from typing import Self

from core.styles import (
    DIGITS,
    change_color,
    change_style,
    clean,
    fill,
    find_mark,
    follow_text,
    has_style,
)

# Pressing Enter in these continues with the same type
LIST_TYPES = ("bullet", "number", "todo", "toggle")
SHORTCUTS = {
    "# ": "h1",
    "## ": "h2",
    "### ": "h3",
    "- ": "bullet",
    "* ": "bullet",
    "+ ": "bullet",
    "1. ": "number",
    "[] ": "todo",
    "> ": "toggle",
    '" ': "quote",
    "---": "divider",
}
# Blocks that cannot be typed in, only selected as a whole
ATOMIC = ("divider", "page", "image", "table")
MAX_INDENT = 8


Place = tuple[int, int]  # (block, cursor)


@dataclass
class Block:
    # text h1 h2 h3 bullet number todo toggle quote callout code divider page image table
    type: str = "text"
    text: str = ""
    checked: bool = False  # only for todo
    indent: int = 0  # how many levels deep
    color: str = ""  # "red" is a text color, "red_back" a background
    open: bool = True  # only for toggle
    styles: str = ""  # the style of each letter (core/styles.py)
    page: int = 0  # only for page: the page the link opens; the text is that page's title
    image: str = ""  # only for image: its name in core/images.py; the text is the caption
    size: int = 0  # only for image: width as a percentage of the page; 0 is its own size
    header: bool = False  # only for table: is the first row a header?
    icon: str = ""  # only for callout: the icon, if it was changed

    def extra(self) -> str:
        """The extra column in the database: every field except type, text and checked."""
        return json.dumps(
            {
                "indent": self.indent,
                "color": self.color,
                "open": self.open,
                "styles": self.styles,
                "page": self.page,
                "image": self.image,
                "size": self.size,
                "header": self.header,
                "icon": self.icon,
            }
        )

    @classmethod
    def load(cls, block_type: str, text: str, checked: bool, extra: str = "{}") -> Self:
        return cls(block_type, text, bool(checked), **json.loads(extra))

    def part(self, start: int, end: int | None = None) -> Self:
        """A copy that holds the text between start and end."""
        return replace(self, text=self.text[start:end], styles=clean(self.styles[start:end]))

    def add(self, other: Self) -> None:
        """Appends the text of other together with its styles."""
        if self.type != "code":
            self.styles = clean(fill(self.text, self.styles) + fill(other.text, other.styles))
        self.text += other.text


class Document:
    """i, first and last are block positions (last is included).

    Cursor is a position in the text.

    Operations return the (block, cursor) place the cursor should go to, or None if there was
    nothing to do.
    """

    def __init__(self, blocks: list[Block] | None = None) -> None:
        self.blocks = blocks or [Block()]
        self.undo_steps: list[list[Block]] = []  # older copies of the block list
        self.redo_steps: list[list[Block]] = []
        self.typing: int | None = None  # position of the block being typed in

    # --- Nesting ---

    def children_end(self, i: int) -> int:
        """The position after the last child of i."""
        end = i + 1
        while end < len(self.blocks) and self.blocks[end].indent > self.blocks[i].indent:
            end += 1
        return end

    def range_end(self, first: int, last: int) -> int:
        """Where the selected blocks and all their children end."""
        return max(self.children_end(i) for i in range(first, last + 1))

    def visible(self) -> list[bool]:
        """For each block: is it on the screen, or inside a closed toggle list?"""
        result = []
        closed = None  # indent of the closed list we are in
        for block in self.blocks:
            if closed is not None and block.indent <= closed:
                closed = None
            result.append(closed is None)
            if closed is None and block.type == "toggle" and not block.open:
                closed = block.indent
        return result

    def neighbor(self, i: int, step: int) -> int | None:
        """The next visible block in the direction of step (-1 up, 1 down), or None."""
        visible = self.visible()
        i += step
        while 0 <= i < len(self.blocks):
            if visible[i]:
                return i
            i += step
        return None

    def fix_indents(self) -> None:
        """A block can be at most one level deeper than the one above it."""
        limit = 0
        for block in self.blocks:
            block.indent = min(block.indent, limit, MAX_INDENT)
            limit = block.indent + 1

    def reveal(self, i: int) -> None:
        """Opens the closed lists that hide i."""
        level = self.blocks[i].indent
        for block in reversed(self.blocks[:i]):
            if block.indent < level:
                level = block.indent
                block.open = True

    # --- Typing ---

    def set_text(self, i: int, text: str, cursor: int | None = None) -> None:
        """cursor: where the cursor is after the change; the end of the text if not given."""
        if text == self.blocks[i].text:
            return
        # Letters typed one after another in the same block count as one step
        if self.typing != i:
            self.remember()
            self.typing = i
        block = self.blocks[i]
        block.styles = follow_text(
            block.text, block.styles, text, len(text) if cursor is None else cursor
        )
        block.text = text

    def end_typing(self) -> None:
        self.typing = None

    def cut(self, i: int, start: int, end: int) -> None:
        """Deletes the selected text between start and end; the caller must call remember."""
        block = self.blocks[i]
        self.blocks[i] = block.part(0, start)
        self.blocks[i].add(block.part(end))

    def split(self, i: int, cursor: int, end: int | None = None) -> Place:
        """Enter. If cursor-end is selected, it is deleted first."""
        if self.blocks[i].type in ATOMIC:
            return self.insert_after(i)
        self.remember()
        if end is not None:
            self.cut(i, cursor, end)
        block = self.blocks[i]
        if block.type == "code":
            block.text = block.text[:cursor] + "\n" + block.text[cursor:]  # code has no styles
            return i, cursor + 1
        # An empty item first moves out, then ends the list
        if block.type in LIST_TYPES and not block.text:
            if block.indent:
                self.shift_range(i, self.children_end(i), -1)
            else:
                block.type = "text"
                block.checked = False
            return i, 0

        new_type = block.type if block.type in LIST_TYPES else "text"
        # Enter at the start: an empty block goes above and the text keeps its type
        if cursor == 0 and block.text:
            self.blocks.insert(i, Block(new_type, indent=block.indent))
            return i + 1, 0
        new = Block(new_type, indent=block.indent)
        new.add(block.part(cursor))
        self.blocks[i] = block.part(0, cursor)
        place = i + 1
        end = self.children_end(i)
        if block.type == "toggle" and not block.open:
            place = end
        # Goes before the children, so that they stay where they are
        elif block.type == "toggle" or end > i + 1:
            new.indent = min(block.indent + 1, MAX_INDENT)
            if block.type == "toggle":
                new.type = "text"
        self.blocks.insert(place, new)
        return place, 0

    def insert_after(self, i: int, new: list[Block] | None = None) -> Place:
        """Adds the blocks in new, or an empty text block, below the block and its children."""
        self.remember()
        place = self.children_end(i)
        new = [replace(b, indent=b.indent + self.blocks[i].indent) for b in new or [Block()]]
        self.blocks[place:place] = new
        self.fix_indents()
        self.reveal(place)
        return place + len(new) - 1, len(new[-1].text)

    def insert_atomic(self, i: int, new: Block) -> Place:
        """Adds a divider, page link, image or table with an empty block below it.

        It replaces an empty text block and goes below any other block.
        """
        if self.blocks[i].text or self.blocks[i].type in ATOMIC:
            i = self.insert_after(i)[0]
        else:
            self.remember()
        self.blocks[i] = replace(new, indent=self.blocks[i].indent)
        self.blocks.insert(i + 1, Block(indent=self.blocks[i].indent))
        return i + 1, 0

    def merge_up(self, i: int) -> Place | None:
        """Backspace at the start of a block.

        Removes the type first, then the indent, then joins the block above.
        """
        block = self.blocks[i]
        if block.type != "text":
            self.remember()
            block.type = "text"
            block.checked = False
            block.page = 0
            block.image = ""
            return i, 0
        if block.indent:
            self.remember()
            self.shift_range(i, self.children_end(i), -1)
            return i, 0
        above = self.neighbor(i, -1)
        return None if above is None else self.join(above, i)

    def merge_down(self, i: int) -> Place | None:
        """Delete at the end: the block below is added to this one."""
        below = self.neighbor(i, 1)
        return None if below is None else self.join(i, below)

    def join(self, above: int, i: int) -> Place | None:
        self.remember()
        first, second = self.blocks[above], self.blocks[i]
        # These are never joined, they are deleted
        if first.type in ATOMIC or second.type in ATOMIC:
            gone = i if second.type in ATOMIC else above
            del self.blocks[gone]
            self.fix_indents()
            return (above, len(first.text)) if gone == i else (i - 1, 0)
        cursor = len(first.text)
        first.add(second)
        end = self.children_end(i)
        del self.blocks[i]
        # The children stay below the joined block
        self.shift_range(i, end - 1, first.indent - second.indent)
        return above, cursor

    def shortcut(self, i: int, cursor: int) -> Place | None:
        """Changes the block's type if a shortcut such as "# " is left of the cursor."""
        block = self.blocks[i]
        prefix = block.text[:cursor]
        block_type = SHORTCUTS.get(prefix)
        if (
            block_type is None
            or block.type == "code"
            or (block_type == "divider" and block.text != prefix)
        ):
            return None
        self.remember()
        block = self.blocks[i] = block.part(cursor)
        block.type = block_type
        block.checked = False
        if block_type != "divider":
            return i, 0
        self.blocks.insert(i + 1, Block(indent=block.indent))
        return i + 1, 0

    def insert_blocks(
        self, i: int, cursor: int, new: list[Block], end: int | None = None
    ) -> Place:
        """Paste.

        Replaces an empty text block, otherwise goes in at the cursor; cursor-end is deleted.
        """
        if self.blocks[i].type in ATOMIC:
            return self.insert_after(i, new)
        self.remember()
        if end is not None:
            self.cut(i, cursor, end)
        block = self.blocks[i]
        if len(new) == 1 and new[0].type == "text":
            self.blocks[i] = block.part(0, cursor)
            self.blocks[i].add(new[0])
            self.blocks[i].add(block.part(cursor))
            return i, cursor + len(new[0].text)
        rest = block.part(cursor)
        cursor_end = len(new[-1].text)
        block = self.blocks[i] = block.part(0, cursor)
        end = self.children_end(i)
        indent = block.indent
        start = i + 1
        if block.type == "text" and not block.text:
            start = i  # in place of the empty block
        elif block.type == "toggle" and not block.open:
            start = end  # below the closed list
        elif end > i + 1:
            indent += 1  # before the children, if there are any
        new = [replace(b, indent=b.indent + indent) for b in new]
        if rest.text:
            new.append(Block(text=rest.text, styles=rest.styles, indent=indent))
        self.blocks[start : max(start, i + 1)] = new
        self.fix_indents()
        self.reveal(start)
        return start + len(new) - 1 - bool(rest.text), cursor_end

    # --- Selected blocks ---

    def set_type(self, first: int, block_type: str, last: int | None = None) -> None:
        self.remember()
        for block in self.blocks[first : (first if last is None else last) + 1]:
            block.type = block_type
            block.checked = False
            block.page = 0
            block.image = ""
            if block_type == "code":
                block.styles = ""

    def set_style(
        self, first: int, last: int, style: int, start: int = 0, end: int | None = None
    ) -> None:
        """Gives the text between start and end this style in every block.

        Removes it if all of it has the style.
        """
        self.remember()
        blocks = [
            block
            for block in self.blocks[first : last + 1]
            if block.type != "code" and block.type not in ATOMIC
        ]
        on = not all(has_style(block.text, block.styles, start, end, style) for block in blocks)
        for block in blocks:
            stop = len(block.text) if end is None else end
            block.styles = change_style(block.text, block.styles, start, stop, style, on)

    def set_text_color(self, i: int, start: int, end: int, color: str) -> None:
        self.remember()
        block = self.blocks[i]
        block.styles = change_color(block.text, block.styles, start, end, color)

    def set_letter_style(self, i: int, place: int, value: int) -> None:
        """The style of a letter that was just typed.

        It is part of the typing step and is not undone separately.
        """
        block = self.blocks[i]
        styles = fill(block.text, block.styles)
        block.styles = clean(styles[:place] + DIGITS[value] + styles[place + 1 :])

    def inline_mark(self, i: int, cursor: int) -> Place | None:
        """Turns a text such as **bold**, just finished left of the cursor, into the style."""
        block = self.blocks[i]
        found = None if block.type == "code" else find_mark(block.text, cursor)
        if found is None:
            return None
        start, mark, style = found
        self.remember()
        new = block.part(0, start)
        inside = block.part(start + len(mark), cursor - len(mark))
        inside.styles = change_style(inside.text, inside.styles, 0, len(inside.text), style, True)
        new.add(inside)
        end = len(new.text)
        new.add(block.part(cursor))
        self.blocks[i] = new
        return i, end

    def set_color(self, first: int, last: int, color: str) -> None:
        self.remember()
        for block in self.blocks[first : last + 1]:
            block.color = color

    def set_table(self, i: int, text: str, header: bool) -> None:
        self.remember()
        self.blocks[i].text, self.blocks[i].header = text, header

    def set_icon(self, i: int, icon: str) -> None:
        self.remember()
        self.blocks[i].icon = icon

    def set_size(self, i: int, size: int) -> None:
        self.remember()
        self.blocks[i].size = size

    def toggle(self, i: int) -> None:
        """Checks a to-do box, or opens and closes a toggle list."""
        self.remember()
        block = self.blocks[i]
        if block.type == "toggle":
            block.open = not block.open
        else:
            block.checked = not block.checked

    def shift(self, first: int, last: int, step: int) -> bool:
        """Tab (step 1) and Shift+Tab (step -1). False if it is not possible."""
        block = self.blocks[first]
        if step == 1 and (
            first == 0
            or block.indent > self.blocks[first - 1].indent
            or block.indent == MAX_INDENT
        ):
            return False
        if step == -1 and block.indent == 0:
            return False
        self.remember()
        self.shift_range(first, self.range_end(first, last), step)
        self.reveal(first)
        return True

    def shift_range(self, start: int, end: int, step: int) -> None:
        for block in self.blocks[start:end]:
            block.indent = max(0, block.indent + step)
        self.fix_indents()

    def move_to(self, first: int, last: int, gap: int) -> int:
        """Moves the blocks and their children in front of the block at gap.

        Returns the new first position.
        """
        end = self.range_end(first, last)
        if first <= gap <= end:
            return first
        self.remember()
        moved = self.blocks[first:end]
        next_to = self.blocks[gap if gap < len(self.blocks) else self.neighbor(gap, -1)]
        change = next_to.indent - moved[0].indent  # lines up with its new neighbor
        for block in moved:
            block.indent = max(0, block.indent + change)
        del self.blocks[first:end]
        start = gap if gap < first else gap - len(moved)
        self.blocks[start:start] = moved
        self.fix_indents()
        return start

    def move_step(self, first: int, last: int, step: int) -> int:
        """Alt+Up / Alt+Down: moves by one visible block; returns the new first position."""
        end = self.range_end(first, last)
        if step == -1:
            above = self.neighbor(first, -1)
            return first if above is None else self.move_to(first, last, above)
        if end == len(self.blocks):
            return first
        below = self.neighbor(end, 1)
        return self.move_to(first, last, len(self.blocks) if below is None else below)

    def delete(self, first: int, last: int) -> Place:
        self.remember()
        above = self.neighbor(first, -1)
        del self.blocks[first : self.range_end(first, last)]
        if not self.blocks:
            self.blocks.append(Block())
        self.fix_indents()
        i = 0 if above is None else above
        return i, 0 if above is None else len(self.blocks[i].text)

    def duplicate(self, first: int, last: int) -> tuple[int, int]:
        """Puts the copies right below; returns the (first, last) positions of the copies."""
        self.remember()
        end = self.range_end(first, last)
        copies = [replace(block) for block in self.blocks[first:end]]
        self.blocks[end:end] = copies
        self.fix_indents()
        return end, end + len(copies) - 1

    # --- Information ---

    def set_titles(self, titles: dict[int, str]) -> None:
        """Sets the text of page links to the current titles of the pages.

        This is not an undo step.
        """
        for block in self.blocks:
            if block.type == "page":
                block.text = titles.get(block.page, block.text)

    def headings(self) -> list[tuple[int, Block]]:
        return [
            (i, block)
            for i, block in enumerate(self.blocks)
            if block.type in ("h1", "h2", "h3") and block.text
        ]

    def number(self, i: int) -> int:
        """The number of a numbered item in its own list."""
        indent = self.blocks[i].indent
        count = 1
        for block in reversed(self.blocks[:i]):
            if block.indent < indent or (block.indent == indent and block.type != "number"):
                break
            count += block.indent == indent
        return count

    def count(self, first: int, last: int) -> tuple[int, int]:
        """The (word, character) count of the selected blocks."""
        text = "\n".join(block.text for block in self.blocks[first : last + 1])
        return len(text.split()), len(text.replace("\n", ""))

    # --- Undo ---

    def remember(self) -> None:
        """Must be called right before a change."""
        self.undo_steps.append([replace(block) for block in self.blocks])
        self.redo_steps.clear()
        self.typing = None

    def replace_all(self, blocks: list[Block]) -> None:
        """Restores an old version: replaces all blocks; can be undone."""
        self.remember()
        self.blocks = blocks or [Block()]

    def undo(self) -> bool:
        return self.go_back(self.undo_steps, self.redo_steps)

    def redo(self) -> bool:
        return self.go_back(self.redo_steps, self.undo_steps)

    def go_back(self, source: list[list[Block]], target: list[list[Block]]) -> bool:
        # Operations that changed nothing are skipped
        while source and source[-1] == self.blocks:
            source.pop()
        if not source:
            return False
        target.append(self.blocks)
        self.blocks = source.pop()
        self.typing = None
        return True
