import unittest

from core.document import Block, Document


def doc(*blocks):
    return Document([Block(*block) for block in blocks])


def content(document):
    return [(block.type, block.text) for block in document.blocks]


class DocumentTest(unittest.TestCase):
    def test_split(self):
        for cursor, first, second in ((0, "", "merhaba"), (3, "mer", "haba"), (7, "merhaba", "")):
            d = doc(("text", "merhaba"))
            self.assertEqual(d.split(0, cursor), (1, 0))
            self.assertEqual(content(d), [("text", first), ("text", second)])

    def test_split_types(self):
        d = doc(("h1", "ab"))
        d.split(0, 1)
        self.assertEqual(content(d), [("h1", "a"), ("text", "b")])

        d = doc(("todo", "ab", True))
        d.split(0, 2)
        self.assertEqual(d.blocks, [Block("todo", "ab", True), Block("todo", "", False)])

        d = doc(("bullet", ""))
        self.assertEqual(d.split(0, 0), (0, 0))
        self.assertEqual(content(d), [("text", "")])

        d = doc(("code", "ab"))
        self.assertEqual(d.split(0, 1), (0, 2))
        self.assertEqual(content(d), [("code", "a\nb")])

    def test_insert_after(self):
        d = doc(("code", "a"), ("text", "b"))
        self.assertEqual(d.insert_after(0), (1, 0))
        self.assertEqual(content(d), [("code", "a"), ("text", ""), ("text", "b")])

    def test_merge(self):
        d = doc(("text", "ab"), ("text", "cd"))
        self.assertEqual(d.merge_up(1), (0, 2))
        self.assertEqual(content(d), [("text", "abcd")])
        self.assertIsNone(d.merge_up(0))

        d = doc(("h1", "x"))
        self.assertEqual(d.merge_up(0), (0, 0))
        self.assertEqual(content(d), [("text", "x")])

    def test_move(self):
        d = doc(("text", "a"), ("text", "b"), ("text", "c"))
        self.assertEqual(d.move(0, 2), 2)
        self.assertEqual([block.text for block in d.blocks], ["b", "c", "a"])
        self.assertEqual(d.move(0, -1), 0)
        self.assertEqual(d.move(2, 3), 2)
        self.assertEqual([block.text for block in d.blocks], ["b", "c", "a"])

    def test_shortcut_number(self):
        d = doc(("text", "# Başlık"), ("text", "#etiket"), ("code", "# yorum"))
        self.assertEqual([d.shortcut(i) for i in range(3)], [True, False, False])
        self.assertEqual(content(d), [("h1", "Başlık"), ("text", "#etiket"), ("code", "# yorum")])

        d = doc(("number", "a"), ("number", "b"), ("text", ""), ("number", "c"))
        self.assertEqual([d.number(i) for i in (0, 1, 3)], [1, 2, 1])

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


if __name__ == "__main__":
    unittest.main()
