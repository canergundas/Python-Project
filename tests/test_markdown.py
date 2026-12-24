import unittest

from core.document import Block
from core.markdown import to_markdown


class MarkdownTest(unittest.TestCase):
    def test_all_types(self):
        blocks = [
            Block("h1", "Başlık"), Block("h2", "Alt"), Block("text", "yazı"),
            Block("bullet", "a"), Block("bullet", "b"), Block("number", "bir"), Block("number", "iki"),
            Block("todo", "bitti", True), Block("todo", "bekliyor"),
            Block("quote", "ilk\nikinci"), Block("code", "x = 1"),
        ]
        self.assertEqual(to_markdown("Sayfa", blocks), """# Sayfa

# Başlık

## Alt

yazı

- a
- b

1. bir
2. iki

- [x] bitti
- [ ] bekliyor

> ilk
> ikinci

```
x = 1
```
""")

    def test_empty(self):
        self.assertEqual(to_markdown("Sayfa", []), "# Sayfa\n")

    def test_code_with_fence(self):
        self.assertIn("````\n```\n````", to_markdown("Sayfa", [Block("code", "```")]))


if __name__ == "__main__":
    unittest.main()
