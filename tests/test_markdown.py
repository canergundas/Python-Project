import random
import unittest

from core.document import Block
from core.markdown import blocks_to_markdown, from_markdown, to_markdown
from core.table import to_text


class ToMarkdownTest(unittest.TestCase):
    def test_all_types(self):
        blocks = [
            Block("h1", "Header"),
            Block("h2", "Child"),
            Block("h3", "Small"),
            Block("text", "text"),
            Block("divider"),
            Block("bullet", "a"),
            Block("bullet", "b", indent=1),
            Block("number", "one"),
            Block("number", "two"),
            Block("todo", "done", True),
            Block("todo", "waiting"),
            Block("toggle", "list"),
            Block("quote", "first\nsecond"),
            Block("callout", "attention"),
            Block("code", "x = 1"),
        ]
        self.assertEqual(
            to_markdown("Page", blocks),
            """# Page

# Header

## Child

### Small

text

---

- a
    - b

1. one
2. two

- [x] done
- [ ] waiting

- list

> first
> second

> 💡 attention

```
x = 1
```
""",
        )

    def test_page_link(self):
        self.assertEqual(blocks_to_markdown([Block("page", "Lessons", page=5)]), "[[Lessons]]\n")

    def test_empty(self):
        self.assertEqual(to_markdown("Page", []), "# Page\n")

    def test_code_with_fence(self):
        self.assertIn("````\n```\n````", to_markdown("Page", [Block("code", "```")]))


class FromMarkdownTest(unittest.TestCase):
    def test_plain_lines(self):
        self.assertEqual(
            from_markdown("one\r\ntwo\n\nthree\n"),
            [Block(text="one"), Block(text="two"), Block(text="three")],
        )
        self.assertEqual(from_markdown(""), [Block()])

    def test_other_writers(self):
        blocks = from_markdown("* a\n\t* b\n+ [X] c\n2) d\n***\n>e\n#label\n-f")
        self.assertEqual(
            [(b.type, b.text, b.indent) for b in blocks],
            [
                ("bullet", "a", 0),
                ("bullet", "b", 1),
                ("todo", "c", 0),
                ("number", "d", 0),
                ("divider", "", 0),
                ("quote", "e", 0),
                ("text", "#label", 0),
                ("text", "-f", 0),
            ],
        )
        self.assertTrue(blocks[2].checked)

    def test_image(self):
        blocks = [
            Block("image", "dog [1]", image="a" * 64 + ".png"),
            Block("text", "![x](images/" + "b" * 64 + ".jpg)"),
        ]
        self.assertEqual(from_markdown(blocks_to_markdown(blocks)), blocks)

    def test_dash_row_stays_in_table(self):
        blocks = [
            Block("table", header=True, text="a\tb\n-\t-\nc\td"),
            Block("table", header=True, text="x\ty"),
        ]
        self.assertEqual(from_markdown(blocks_to_markdown(blocks)), blocks)

    def test_callout_icon(self):
        blocks = [Block("callout", "fire", icon="🔥"), Block("quote", "quote")]
        self.assertEqual(from_markdown(blocks_to_markdown(blocks)), blocks)

    def test_code(self):
        self.assertEqual(
            from_markdown("```python\ndef f():\n    # comment\n\n    return 1\n```\nend"),
            [Block("code", "def f():\n    # comment\n\n    return 1"), Block(text="end")],
        )
        self.assertEqual(
            from_markdown("- a\n\t```\n\tif x:\n\t\treturn\n\t```"),
            [Block("bullet", "a"), Block("code", "if x:\n\treturn", indent=1)],
        )
        self.assertEqual(from_markdown("```\nhalf"), [Block("code", "half")])

    def test_styles(self):
        block = Block("bullet", "thick or key", styles="111110000ggg")
        self.assertEqual(blocks_to_markdown([block]), "- **thick** or `key`\n")
        self.assertEqual(from_markdown("- **thick** or `key`"), [block])
        self.assertEqual(from_markdown("```\n**a**\n```"), [Block("code", "**a**")])

    def test_round_trip(self):
        """Every saved page must be the same when it is read back (random pages)."""
        texts = [
            "a",
            "ığüşöçİ 😀",
            "# not a heading",
            "- not an item",
            "1. x",
            "> x",
            "---",
            "\\ters",
            "\\\\server\\folder",
            "\\# x",
            "```",
            "[] x",
            "*a*",
            "* x *a*",
            "**",
            "~b~ `",
        ]
        types = [
            "text",
            "h1",
            "h2",
            "h3",
            "bullet",
            "number",
            "todo",
            "quote",
            "callout",
            "code",
            "divider",
        ]
        for seed in range(300):
            r = random.Random(seed)
            blocks = []
            for _ in range(r.randint(1, 10)):
                block_type = r.choice(types)
                text = "" if block_type == "divider" else r.choice(texts)
                if block_type in ("code", "quote", "callout") and r.random() < 0.5:
                    text += "\n    second\n" if block_type == "code" else "\nsecond"
                styles = (
                    ""
                    if block_type == "code" or r.random() < 0.6
                    else r.choice("128g") * len(text)
                )
                nested = blocks and blocks[-1].type in ("bullet", "number", "todo")
                level = r.randint(0, blocks[-1].indent + 1) if nested else 0
                blocks.append(
                    Block(block_type, text, block_type == "todo" and r.random() < 0.5, level)
                )
                if (
                    from_markdown(blocks_to_markdown([Block("bullet", text, styles=styles)]))[
                        0
                    ].styles
                    == styles
                ):
                    # Some styles cannot be written in Markdown (such as making the text "**" bold)
                    blocks[-1].styles = styles
            with self.subTest(seed=seed):
                self.assertEqual(from_markdown(blocks_to_markdown(blocks)), blocks)


class TableAndImageTest(unittest.TestCase):
    def test_table_roundtrip(self):
        blocks = [
            Block(text="top"),
            Block("table", header=True, text="Name\tNote\na|b\t**5**\n\t"),
            Block(text="sub"),
            Block("table", header=True, text="single"),
        ]
        text = blocks_to_markdown(blocks)
        self.assertIn("| Name | Note |\n| --- | --- |\n| a\\|b | **5** |\n|  |  |\n", text)
        self.assertEqual(from_markdown(text), blocks)

    def test_random_tables(self):
        r = random.Random(3)
        for _ in range(500):
            rows = [
                ["".join(r.choices("ab|\\*- `", k=r.randint(0, 4))).strip() for _ in range(2)]
                for _ in range(r.randint(1, 3))
            ]
            table = [Block("table", header=True, text=to_text(rows))]
            self.assertEqual(from_markdown(blocks_to_markdown(table)), table, rows)

    def test_table_from_other_programs(self):
        text = "Text\n| a | b |\n|:--|--:|\n| c |\nend"
        self.assertEqual(
            from_markdown(text),
            [Block(text="Text"), Block("table", header=True, text="a\tb\nc"), Block(text="end")],
        )

    def test_pipes_without_line_are_text(self):
        self.assertEqual(from_markdown("| a |\n\n|"), [Block(text="| a |"), Block(text="|")])

    def test_image(self):
        self.assertEqual(
            blocks_to_markdown([Block("image", "Cat", image="ab.png")]), "![Cat](images/ab.png)\n"
        )


if __name__ == "__main__":
    unittest.main()
