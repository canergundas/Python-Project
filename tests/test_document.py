import random
import unittest

from core.document import ATOMIC, MAX_INDENT, SHORTCUTS, Block, Document
from core.styles import BOLD, ITALIC

TYPES = (
    "text",
    "h1",
    "h2",
    "h3",
    "bullet",
    "number",
    "todo",
    "toggle",
    "quote",
    "callout",
    "code",
    "divider",
)


def doc(*blocks):
    return Document([Block(*block) for block in blocks])


def tree(text):
    """Builds a document from indented lines such as "a", " b".

    "+" is a closed list, "-" an open one.
    """
    blocks = []
    for line in text.split("|"):
        name = line.lstrip()
        block = Block("text", name, indent=(len(line) - len(name)) // 2)
        if name[0] in "+-":
            block = Block("toggle", name[1:], indent=block.indent, open=name[0] == "-")
        blocks.append(block)
    return Document(blocks)


def content(document):
    return [(block.type, block.text) for block in document.blocks]


def shape(document):
    return "|".join("  " * block.indent + block.text for block in document.blocks)


class WritingTest(unittest.TestCase):
    def test_split(self):
        for cursor, first, second in ((0, "", "welcome"), (3, "wel", "come"), (7, "welcome", "")):
            d = doc(("text", "welcome"))
            self.assertEqual(d.split(0, cursor), (1, 0))
            self.assertEqual(content(d), [("text", first), ("text", second)])

    def test_split_types(self):
        for block_type in TYPES:
            if block_type in ("code", "divider"):
                continue
            next_type = block_type if block_type in ("bullet", "number", "todo") else "text"
            d = doc((block_type, "ab"))
            self.assertEqual(d.split(0, 1), (1, 0))
            self.assertEqual(content(d), [(block_type, "a"), (next_type, "b")])

        d = doc(("todo", "ab", True))
        d.split(0, 2)
        self.assertEqual(d.blocks, [Block("todo", "ab", True), Block("todo", "", False)])

        d = doc(("code", "ab"))
        self.assertEqual(d.split(0, 1), (0, 2))
        self.assertEqual(content(d), [("code", "a\nb")])

    def test_split_at_start_keeps_type(self):
        d = doc(("h1", "title"))
        self.assertEqual(d.split(0, 0), (1, 0))
        self.assertEqual(content(d), [("text", ""), ("h1", "title")])

    def test_empty_list_item(self):
        d = Document([Block("bullet", "a"), Block("bullet", "", indent=1)])
        self.assertEqual(d.split(1, 0), (1, 0))
        self.assertEqual((d.blocks[1].type, d.blocks[1].indent), ("bullet", 0))
        d.split(1, 0)
        self.assertEqual(d.blocks[1].type, "text")

    def test_split_toggle(self):
        d = tree("-a|  b")
        self.assertEqual(d.split(0, 1), (1, 0))
        self.assertEqual(shape(d), "a|  |  b")
        d = tree("+a|  b|c")
        self.assertEqual(d.split(0, 1), (2, 0))
        self.assertEqual(shape(d), "a|  b||c")
        self.assertEqual(d.blocks[2].type, "toggle")

    def test_children_stay_with_their_parent(self):
        d = Document([Block("bullet", "ab"), Block("text", "c", indent=1)])
        self.assertEqual(d.split(0, 1), (1, 0))
        self.assertEqual(shape(d), "a|  b|  c")
        self.assertEqual(d.blocks[1].type, "bullet")
        d = tree("a|  p|q|  r|    s")
        d.merge_up(2)
        self.assertEqual(shape(d), "a|  pq|    r|      s")
        d = tree("a|  b|    c|d")
        d.merge_down(0)
        self.assertEqual(shape(d), "ab|  c|d")

    def test_insert_after(self):
        d = doc(("code", "a"), ("text", "b"))
        self.assertEqual(d.insert_after(0), (1, 0))
        self.assertEqual(content(d), [("code", "a"), ("text", ""), ("text", "b")])

    def test_insert_divider(self):
        d = doc(("text", "urgent"), ("text", ""))
        self.assertEqual(d.insert_atomic(0, Block("divider")), (2, 0))
        self.assertEqual(
            content(d), [("text", "urgent"), ("divider", ""), ("text", ""), ("text", "")]
        )
        d.undo()
        self.assertEqual(d.insert_atomic(1, Block("divider")), (2, 0))
        self.assertEqual(content(d), [("text", "urgent"), ("divider", ""), ("text", "")])

    def test_paste_keeps_children(self):
        new = [Block(text="x"), Block(text="y")]
        for start, expected in (
            ("+a|  b", "a|  b|x|y"),
            ("-a|  b", "a|  x|  y|  b"),
            ("a|  b", "a|  x|  y|  b"),
        ):
            d = tree(start)
            d.insert_blocks(0, 1, new)
            self.assertEqual(shape(d), expected)

    def test_merge_up(self):
        d = doc(("text", "ab"), ("text", "cd"))
        self.assertEqual(d.merge_up(1), (0, 2))
        self.assertEqual(content(d), [("text", "abcd")])
        self.assertIsNone(d.merge_up(0))

    def test_merge_up_steps(self):
        d = Document([Block("text", "a"), Block("todo", "b", True, indent=1)])
        d.merge_up(1)
        self.assertEqual(d.blocks[1], Block("text", "b", indent=1))
        d.merge_up(1)
        self.assertEqual(d.blocks[1], Block("text", "b"))
        self.assertEqual(d.merge_up(1), (0, 1))
        self.assertEqual(content(d), [("text", "ab")])

    def test_merge_over_closed_toggle(self):
        d = tree("+a|  inner|b")
        self.assertEqual(d.merge_up(2), (0, 1))
        self.assertEqual(shape(d), "ab|  inner")

    def test_merge_divider(self):
        d = doc(("text", "a"), ("divider", ""), ("text", "b"))
        self.assertEqual(d.merge_up(2), (1, 0))
        self.assertEqual(content(d), [("text", "a"), ("text", "b")])
        d = doc(("text", "a"), ("divider", ""), ("text", "b"))
        self.assertEqual(d.merge_down(0), (0, 1))
        self.assertEqual(content(d), [("text", "a"), ("text", "b")])

    def test_merge_down(self):
        d = Document([Block("text", "a"), Block("bullet", "b", indent=1)])
        self.assertEqual(d.merge_down(0), (0, 1))
        self.assertEqual(content(d), [("text", "ab")])
        self.assertIsNone(d.merge_down(0))

    def test_shortcuts(self):
        for prefix, block_type in SHORTCUTS.items():
            d = doc(("text", prefix))
            place = d.shortcut(0, len(prefix))
            self.assertEqual(d.blocks[0].type, block_type)
            self.assertEqual(d.blocks[0].text, "")
            self.assertEqual(place, (1, 0) if block_type == "divider" else (0, 0))
        d = doc(("bullet", "[] egg"))
        d.shortcut(0, 3)
        self.assertEqual(content(d), [("todo", "egg")])

    def test_not_shortcuts(self):
        for block_type, text, cursor in (
            ("text", "#label", 1),
            ("text", "a # ", 4),
            ("code", "# notes", 2),
            ("text", "---text", 3),
            ("text", "", 0),
        ):
            self.assertIsNone(doc((block_type, text)).shortcut(0, cursor))

    def test_insert_blocks(self):
        d = doc(("text", "abcd"))
        self.assertEqual(d.insert_blocks(0, 2, [Block(text="X")]), (0, 3))
        self.assertEqual(content(d), [("text", "abXcd")])
        new = [Block("h1", "B"), Block("bullet", "m"), Block("bullet", "n", indent=1)]
        self.assertEqual(d.insert_blocks(0, 2, new), (3, 1))
        self.assertEqual(
            content(d),
            [("text", "ab"), ("h1", "B"), ("bullet", "m"), ("bullet", "n"), ("text", "Xcd")],
        )
        d = doc(("text", ""), ("text", "end"))
        self.assertEqual(d.insert_blocks(0, 0, new), (2, 1))
        self.assertEqual(
            content(d), [("h1", "B"), ("bullet", "m"), ("bullet", "n"), ("text", "end")]
        )


class SelectionTest(unittest.TestCase):
    def test_shift(self):
        d = tree("a|b|  c")
        self.assertFalse(d.shift(0, 0, 1))
        self.assertTrue(d.shift(1, 1, 1))
        self.assertEqual(shape(d), "a|  b|    c")
        self.assertFalse(d.shift(1, 1, 1))
        self.assertTrue(d.shift(1, 1, -1))
        self.assertEqual(shape(d), "a|b|  c")
        self.assertFalse(d.shift(1, 1, -1))

    def test_shift_opens_closed_toggle(self):
        d = tree("+a|  x|b")
        self.assertTrue(d.shift(2, 2, 1))
        self.assertEqual(d.visible(), [True, True, True])

    def test_max_indent(self):
        d = Document(
            [Block(text=str(n), indent=n) for n in range(MAX_INDENT + 1)]
            + [Block(indent=MAX_INDENT)]
        )
        self.assertFalse(d.shift(MAX_INDENT + 1, MAX_INDENT + 1, 1))

    def test_visible_and_neighbor(self):
        d = tree("+a|  b|    c|d|-e|  f")
        self.assertEqual(d.visible(), [True, False, False, True, True, True])
        self.assertEqual(
            [d.neighbor(0, 1), d.neighbor(3, -1), d.neighbor(0, -1), d.neighbor(5, 1)],
            [3, 0, None, None],
        )
        d.toggle(0)
        self.assertEqual(d.visible(), [True] * 6)

    def test_nested_closed_toggles(self):
        d = tree("-a|  +b|    c|  d")
        self.assertEqual(d.visible(), [True, True, False, True])
        d.toggle(0)
        self.assertEqual(d.visible(), [True, False, False, False])

    def test_move_to(self):
        d = tree("a|b|c")
        self.assertEqual(d.move_to(0, 0, 3), 2)
        self.assertEqual(shape(d), "b|c|a")
        self.assertEqual(d.move_to(2, 2, 0), 0)
        self.assertEqual(shape(d), "a|b|c")
        for gap in (1, 2):
            self.assertEqual(d.move_to(1, 1, gap), 1)
        self.assertEqual(len(d.undo_steps), 2)

    def test_move_children(self):
        d = tree("a|  b|c|  d")
        self.assertEqual(d.move_to(0, 0, 3), 1)
        self.assertEqual(shape(d), "c|  a|    b|  d")
        d = tree("a|  b")
        self.assertEqual(d.move_to(0, 0, 1), 0)
        self.assertEqual(shape(d), "a|  b")

    def test_move_step(self):
        d = tree("a|b|+c|  x|d")
        self.assertEqual(d.move_step(0, 0, -1), 0)
        self.assertEqual(d.move_step(1, 1, 1), 3)
        self.assertEqual(shape(d), "a|c|  x|b|d")
        self.assertEqual(d.move_step(3, 3, -1), 1)
        self.assertEqual(shape(d), "a|b|c|  x|d")
        self.assertEqual(d.move_step(4, 4, 1), 4)
        self.assertEqual(d.move_step(2, 2, 1), 3)
        self.assertEqual(shape(d), "a|b|d|c|  x")

    def test_move_below_closed_toggle(self):
        for move in (lambda d: d.move_to(0, 0, 3), lambda d: d.move_step(0, 0, 1)):
            d = tree("a|+b|  c")
            self.assertEqual(move(d), 2)
            self.assertEqual(shape(d), "b|  c|a")

    def test_delete(self):
        d = tree("a|b|  c|d")
        self.assertEqual(d.delete(1, 1), (0, 1))
        self.assertEqual(shape(d), "a|d")
        self.assertEqual(d.delete(0, 1), (0, 0))
        self.assertEqual(d.blocks, [Block()])

    def test_duplicate(self):
        d = tree("a|  b|c")
        self.assertEqual(d.duplicate(0, 0), (2, 3))
        self.assertEqual(shape(d), "a|  b|a|  b|c")
        d.set_text(2, "z")
        self.assertEqual(d.blocks[0].text, "a")

    def test_type_and_color(self):
        d = doc(("todo", "a", True), ("text", "b"), ("text", "c"))
        d.set_type(0, "h1", 1)
        self.assertEqual(d.blocks, [Block("h1", "a"), Block("h1", "b"), Block("text", "c")])
        d.set_color(1, 2, "red")
        self.assertEqual([block.color for block in d.blocks], ["", "red", "red"])

    def test_number(self):
        d = Document(
            [Block("number", indent=n) for n in (0, 1, 1, 0)] + [Block(), Block("number")]
        )
        self.assertEqual([d.number(i) for i in (0, 1, 2, 3, 5)], [1, 1, 2, 2, 1])

    def test_count(self):
        self.assertEqual(
            doc(("text", "both words"), ("text", ""), ("text", "up")).count(0, 2), (3, 12)
        )

    def test_save_and_load(self):
        for block in (
            Block(),
            Block("todo", "ğ", True, 2, "red_back"),
            Block("toggle", "x", open=False),
            Block(text="ab", styles="01"),
        ):
            self.assertEqual(
                Block.load(block.type, block.text, int(block.checked), block.extra()), block
            )
        self.assertEqual(Block.load("text", "old", 0), Block("text", "old"))


class TextStyleTest(unittest.TestCase):
    def test_split_and_merge(self):
        d = Document([Block("text", "abcd", styles="0110")])
        d.split(0, 2)
        self.assertEqual([b.styles for b in d.blocks], ["01", "10"])
        d.merge_up(1)
        self.assertEqual(d.blocks, [Block("text", "abcd", styles="0110")])
        d.insert_blocks(0, 2, [Block(text="XY", styles="22")])
        self.assertEqual(d.blocks[0].styles, "012210")
        d.insert_blocks(0, 1, [Block(text="p"), Block(text="r")])
        self.assertEqual([b.styles for b in d.blocks], ["", "", "", "12210"])

    def test_set_style(self):
        d = Document(
            [Block(text="ab", styles="11"), Block("code", "x"), Block(text="cd"), Block()]
        )
        d.set_style(0, 3, BOLD)
        self.assertEqual([b.styles for b in d.blocks], ["11", "", "11", ""])
        d.set_style(0, 3, BOLD)
        self.assertEqual([b.styles for b in d.blocks], ["", "", "", ""])
        d.set_style(0, 0, ITALIC, 1, 2)
        self.assertEqual(d.blocks[0].styles, "02")
        d.set_type(0, "code")
        self.assertEqual(d.blocks[0].styles, "")

    def test_inline_mark(self):
        d = Document([Block(text="x **ab** y", styles="0000200000")])
        self.assertEqual(d.inline_mark(0, 8), (0, 4))
        self.assertEqual(d.blocks, [Block(text="x ab y", styles="003100")])
        d.undo()
        self.assertEqual(d.blocks[0].text, "x **ab** y")
        self.assertIsNone(doc(("code", "**a**")).inline_mark(0, 5))


class PageLinkTest(unittest.TestCase):
    def test_titles_and_headings(self):
        d = Document(
            [
                Block("page", "Old", page=5),
                Block("page", "Deleted", page=6),
                Block("h2", "B"),
                Block("h1", ""),
            ]
        )
        d.set_titles({5: "New"})
        self.assertEqual([b.text for b in d.blocks], ["New", "Deleted", "B", ""])
        self.assertEqual(d.headings(), [(2, d.blocks[2])])
        self.assertFalse(d.undo())

    def test_not_editable(self):
        link = Block("page", "Page", page=5)
        d = Document([link, Block(text="a")])
        d.split(0, 2)
        d.insert_blocks(0, 2, [Block(text="x")])
        self.assertEqual(
            content(d), [("page", "Page"), ("text", "x"), ("text", ""), ("text", "a")]
        )
        d.set_type(0, "text")
        self.assertEqual(d.blocks[0], Block(text="Page"))


class UndoTest(unittest.TestCase):
    def test_replace_all(self):
        d = doc(("text", "new"))
        d.replace_all([Block("h1", "old")])
        self.assertEqual(content(d), [("h1", "old")])
        d.undo()
        self.assertEqual(content(d), [("text", "new")])
        d.replace_all([])
        self.assertEqual(content(d), [("text", "")])

    def test_undo(self):
        d = doc(("text", ""))
        d.set_text(0, "a")
        d.set_text(0, "ab")
        d.split(0, 1)
        last = content(d)
        d.undo()
        self.assertEqual(content(d), [("text", "ab")])
        d.undo()
        self.assertEqual(content(d), [("text", "")])
        self.assertFalse(d.undo())
        d.redo()
        d.redo()
        self.assertEqual(content(d), last)
        d.undo()
        d.set_text(0, "z")
        self.assertFalse(d.redo())

    def test_end_typing(self):
        d = doc(("text", ""))
        d.set_text(0, "a")
        d.end_typing()
        d.set_text(0, "ab")
        d.undo()
        self.assertEqual(content(d), [("text", "a")])

    def test_steps_without_change_are_skipped(self):
        d = doc(("text", "a"))
        d.set_text(0, "ab")
        d.set_type(0, "text")
        d.set_color(0, 0, "")
        self.assertTrue(d.undo())
        self.assertEqual(content(d), [("text", "a")])
        self.assertFalse(d.undo())


class RandomTest(unittest.TestCase):
    """Performs random operations and checks at each step that the document is still consistent."""

    def random_step(self, d, r):
        i = r.randrange(len(d.blocks))
        last = r.randrange(i, len(d.blocks))
        cursor = r.randint(0, len(d.blocks[i].text))
        step = r.choice((-1, 1))
        place = r.choice(
            (
                lambda: d.split(i, cursor),
                lambda: d.split(i, cursor),
                lambda: d.insert_after(i),
                lambda: d.merge_up(i),
                lambda: d.merge_down(i),
                lambda: d.shortcut(i, cursor),
                lambda: d.insert_blocks(
                    i,
                    cursor,
                    [
                        Block(r.choice(TYPES[:-1]), "y", indent=n % 2)
                        for n in range(r.randint(1, 3))
                    ],
                ),
                lambda: d.delete(i, last) if r.random() < 0.3 else None,
                lambda: (
                    d.set_text(i, d.blocks[i].text + r.choice(("a", "# ", "\n")))
                    if d.blocks[i].type not in ATOMIC
                    else None
                ),
                lambda: d.set_type(i, r.choice(TYPES[:-1]), last),
                lambda: d.insert_atomic(
                    i,
                    r.choice(
                        (
                            Block("divider"),
                            Block("page", "S", page=3),
                            Block("image", "g", image="x"),
                            Block("table", "a\tb\nc\td"),
                        )
                    ),
                ),
                lambda: d.toggle(i),
            )
        )()
        if place is None:
            r.choice(
                (
                    lambda: d.shift(i, last, step),
                    lambda: d.move_step(i, last, step),
                    lambda: d.move_to(i, last, r.randint(0, len(d.blocks))),
                    lambda: d.duplicate(i, last) if len(d.blocks) < 40 else None,
                    lambda: d.set_color(i, last, "red"),
                    lambda: d.set_style(
                        i, last, r.choice((1, 2, 4, 8, 16)), *sorted((cursor, r.randint(0, 4)))
                    ),
                )
            )()
        return place

    def test_random_steps(self):
        for seed in range(150):
            r = random.Random(seed)
            d = Document(
                [
                    Block(r.choice(TYPES[:-1]), "abc"[: r.randint(0, 3)])
                    for _ in range(r.randint(1, 6))
                ]
            )
            start = [Block(**vars(block)) for block in d.blocks]
            for _ in range(60):
                place = self.random_step(d, r)
                with self.subTest(seed=seed):
                    self.assertTrue(d.blocks)
                    limit = 0
                    for block in d.blocks:
                        self.assertLessEqual(block.indent, min(limit, MAX_INDENT))
                        limit = block.indent + 1
                        self.assertFalse(block.type == "divider" and block.text)
                        self.assertIn(len(block.styles), (0, len(block.text)))
                        self.assertFalse(block.type == "code" and block.styles)
                        self.assertEqual(
                            (block.text, block.page) if block.type == "page" else block.page,
                            ("S", 3) if block.type == "page" else 0,
                        )
                        self.assertEqual(block.image, "x" if block.type == "image" else "")
                        self.assertTrue(
                            block.type != "table"
                            or block.text == "a\tb\nc\td"
                            and not block.styles
                        )
                    if place:
                        self.assertLess(place[0], len(d.blocks))
                        self.assertLessEqual(place[1], len(d.blocks[place[0]].text))
            end = [Block(**vars(block)) for block in d.blocks]
            while d.undo():
                pass
            self.assertEqual(d.blocks, start)
            while d.redo():
                pass
            self.assertEqual(d.blocks, end)


if __name__ == "__main__":
    unittest.main()
