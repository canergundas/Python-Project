import unittest

from core.document import Block, Document
from core.history import History
from core.images import LIMIT, Images
from core.store import Store

PNG = b"\x89PNG\r\n\x1a\n"


class ImagesTest(unittest.TestCase):
    def setUp(self):
        self.store = Store(":memory:")
        self.addCleanup(self.store.close)
        self.history = History(self.store.db)
        self.images = Images(self.store.db)

    def test_add_and_load(self):
        name = self.images.add(PNG + b"1")
        self.assertTrue(name.endswith(".png"))
        self.assertEqual(self.images.add(PNG + b"1"), name)
        self.assertEqual(self.images.load(name), PNG + b"1")
        self.assertIsNone(self.images.load("missing"))
        self.assertTrue(self.images.add(b"\xff\xd8\xff\xe0").endswith(".jpg"))

    def test_rejected(self):
        for data in (b"", b"welcome", PNG + b"0" * LIMIT):
            with self.assertRaises(ValueError):
                self.images.add(data)

    def test_block_keeps_image(self):
        page = self.store.add_page(None, "Page")
        block = Block("image", "caption", image=self.images.add(PNG))
        self.store.save_blocks(page, [block])
        self.assertEqual(self.store.load_blocks(page), [block])
        document = Document([Block("image", "caption", image="x")])
        document.merge_up(0)
        self.assertEqual(document.blocks, [Block(text="caption")])

    def test_clean(self):
        page = self.store.add_page(None, "Page")
        shown, old, unused = (self.images.add(PNG + bytes([n])) for n in range(3))
        self.history.add(page, [Block("image", image=old)])
        self.store.save_blocks(page, [Block("image", image=shown)])
        self.images.clean()
        self.assertEqual(
            [self.images.load(name) is not None for name in (shown, old, unused)],
            [True, True, False],
        )

    def test_covers(self):
        parent = self.store.add_page(None, "Gallery")
        a, b = self.store.add_page(parent, "a"), self.store.add_page(parent, "b")
        self.store.save_blocks(
            a, [Block(text="x"), Block("image", image="one"), Block("image", image="two")]
        )
        self.store.save_blocks(b, [Block(text="x")])
        self.assertEqual(self.images.covers(parent), {a: "one"})


if __name__ == "__main__":
    unittest.main()
