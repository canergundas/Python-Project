import random
import unittest

from core.document import Block, Document
from core.markdown import blocks_to_markdown, from_markdown, to_markdown
from core.table import to_text


class ToMarkdownTest(unittest.TestCase):
    def test_all_types(self):
        blocks = [
            Block("h1", "Başlık"), Block("h2", "Alt"), Block("h3", "Küçük"), Block("text", "yazı"), Block("divider"),
            Block("bullet", "a"), Block("bullet", "b", indent=1), Block("number", "bir"), Block("number", "iki"),
            Block("todo", "bitti", True), Block("todo", "bekliyor"), Block("toggle", "liste"),
            Block("quote", "ilk\nikinci"), Block("callout", "dikkat"), Block("code", "x = 1"),
        ]
        self.assertEqual(to_markdown("Sayfa", blocks), """# Sayfa

# Başlık

## Alt

### Küçük

yazı

---

- a
    - b

1. bir
2. iki

- [x] bitti
- [ ] bekliyor

- liste

> ilk
> ikinci

> 💡 dikkat

```
x = 1
```
""")

    def test_page_link(self):
        self.assertEqual(blocks_to_markdown([Block("page", "Dersler", page=5)]), "[[Dersler]]\n")

    def test_empty(self):
        self.assertEqual(to_markdown("Sayfa", []), "# Sayfa\n")

    def test_code_with_fence(self):
        self.assertIn("````\n```\n````", to_markdown("Sayfa", [Block("code", "```")]))


class FromMarkdownTest(unittest.TestCase):
    def test_plain_lines(self):
        self.assertEqual(from_markdown("bir\r\niki\n\nüç\n"), [Block(text="bir"), Block(text="iki"), Block(text="üç")])
        self.assertEqual(from_markdown(""), [Block()])

    def test_other_writers(self):
        blocks = from_markdown("* a\n\t* b\n+ [X] c\n2) d\n***\n>e\n#etiket\n-f")
        self.assertEqual([(b.type, b.text, b.indent) for b in blocks], [
            ("bullet", "a", 0), ("bullet", "b", 1), ("todo", "c", 0), ("number", "d", 0),
            ("divider", "", 0), ("quote", "e", 0), ("text", "#etiket", 0), ("text", "-f", 0)])
        self.assertTrue(blocks[2].checked)

    def test_image(self):
        blocks = [Block("image", "köpek [1]", image="a" * 64 + ".png"), Block("text", "![x](images/" + "b" * 64 + ".jpg)")]
        self.assertEqual(from_markdown(blocks_to_markdown(blocks)), blocks)

    def test_dash_row_stays_in_table(self):
        blocks = [Block("table", header=True, text="a\tb\n-\t-\nc\td"), Block("table", header=True, text="x\ty")]
        self.assertEqual(from_markdown(blocks_to_markdown(blocks)), blocks)

    def test_callout_icon(self):
        blocks = [Block("callout", "yangın", icon="🔥"), Block("quote", "alıntı")]
        self.assertEqual(from_markdown(blocks_to_markdown(blocks)), blocks)

    def test_code(self):
        self.assertEqual(from_markdown("```python\ndef f():\n    # yorum\n\n    return 1\n```\nson"),
                         [Block("code", "def f():\n    # yorum\n\n    return 1"), Block(text="son")])
        self.assertEqual(from_markdown("- a\n\t```\n\tif x:\n\t\treturn\n\t```"),
                         [Block("bullet", "a"), Block("code", "if x:\n\treturn", indent=1)])
        self.assertEqual(from_markdown("```\nyarım"), [Block("code", "yarım")])

    def test_styles(self):
        block = Block("bullet", "kalın ve kod", styles="111110000ggg")
        self.assertEqual(blocks_to_markdown([block]), "- **kalın** ve `kod`\n")
        self.assertEqual(from_markdown("- **kalın** ve `kod`"), [block])
        self.assertEqual(from_markdown("```\n**a**\n```"), [Block("code", "**a**")])

    def test_round_trip(self):
        """Kaydedilen her sayfa geri okununca aynı kalmalı (rastgele sayfalar)."""
        texts = ["a", "ığüşöçİ 😀", "# başlık değil", "- madde değil", "1. x", "> x", "---", "\\ters", "\\\\sunucu\\klasör", "\\# x", "```", "[] x", "*a*", "* x *a*", "**", "~b~ `"]
        types = ["text", "h1", "h2", "h3", "bullet", "number", "todo", "quote", "callout", "code", "divider"]
        for seed in range(300):
            r = random.Random(seed)
            blocks = []
            for _ in range(r.randint(1, 10)):
                type = r.choice(types)
                text = "" if type == "divider" else r.choice(texts)
                if type in ("code", "quote", "callout") and r.random() < 0.5:
                    text += "\n    ikinci\n" if type == "code" else "\nikinci"
                styles = "" if type == "code" or r.random() < 0.6 else r.choice("128g") * len(text)
                nested = blocks and blocks[-1].type in ("bullet", "number", "todo")
                level = r.randint(0, blocks[-1].indent + 1) if nested else 0
                blocks.append(Block(type, text, type == "todo" and r.random() < 0.5, level))
                if from_markdown(blocks_to_markdown([Block("bullet", text, styles=styles)]))[0].styles == styles:
                    blocks[-1].styles = styles    # bazı biçimler Markdown'da yazılamaz ("**" yazısını kalın yapmak gibi)
            with self.subTest(seed=seed):
                self.assertEqual(from_markdown(blocks_to_markdown(blocks)), blocks)


class TableAndImageTest(unittest.TestCase):
    def test_table_roundtrip(self):
        blocks = [Block(text="üst"), Block("table", header=True, text="Ad\tNot\na|b\t**5**\n\t"), Block(text="alt"), Block("table", header=True, text="tek")]
        text = blocks_to_markdown(blocks)
        self.assertIn("| Ad | Not |\n| --- | --- |\n| a\\|b | **5** |\n|  |  |\n", text)
        self.assertEqual(from_markdown(text), blocks)

    def test_random_tables(self):
        r = random.Random(3)
        for _ in range(500):
            rows = [["".join(r.choices("ab|\\*- `", k=r.randint(0, 4))).strip() for _ in range(2)] for _ in range(r.randint(1, 3))]
            table = [Block("table", header=True, text=to_text(rows))]
            self.assertEqual(from_markdown(blocks_to_markdown(table)), table, rows)

    def test_table_from_other_programs(self):
        text = "Yazı\n| a | b |\n|:--|--:|\n| c |\nson"
        self.assertEqual(from_markdown(text), [Block(text="Yazı"), Block("table", header=True, text="a\tb\nc"), Block(text="son")])

    def test_pipes_without_line_are_text(self):
        self.assertEqual(from_markdown("| a |\n\n|"), [Block(text="| a |"), Block(text="|")])

    def test_image(self):
        self.assertEqual(blocks_to_markdown([Block("image", "Kedi", image="ab.png")]), "![Kedi](images/ab.png)\n")


if __name__ == "__main__":
    unittest.main()
