import tempfile
import unittest
from pathlib import Path

from core.document import Block
from core.export import export_all, safe_name
from core.images import Images
from core.store import Store


class TestExport(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self.db_path = str(Path(self.tmpdir.name) / "notes.db")
        self.out_dir = Path(self.tmpdir.name) / "exported"
        self.store = Store(self.db_path)

    def tearDown(self):
        self.store.close()
        self.tmpdir.cleanup()

    def test_empty_workspace(self):
        self.assertEqual(export_all(self.store, self.out_dir), 0)
        self.assertTrue(self.out_dir.is_dir())
        self.assertEqual(list(self.out_dir.iterdir()), [])

    def test_nested_pages_and_trash_excluded(self):
        root = self.store.add_page(None, "Lessons")
        child = self.store.add_page(root, "Python 101")
        grand = self.store.add_page(child, "Week 1")
        trashed = self.store.add_page(root, "Deleted")

        self.store.save_blocks(root, [Block("text", "Main note ığüşöçİ")])
        self.store.save_blocks(child, [Block("todo", "Homework", True)])
        self.store.save_blocks(grand, [Block("h2", "Introduction")])
        self.store.trash_page(trashed)

        count = export_all(self.store, self.out_dir)
        self.assertEqual(count, 3)

        root_md = (self.out_dir / "Lessons.md").read_text(encoding="utf-8")
        child_md = (self.out_dir / "Lessons" / "Python 101.md").read_text(encoding="utf-8")
        grand_md = (self.out_dir / "Lessons" / "Python 101" / "Week 1.md").read_text(
            encoding="utf-8"
        )

        self.assertIn("Main note ığüşöçİ", root_md)
        self.assertIn("- [x] Homework", child_md)
        self.assertIn("## Introduction", grand_md)
        self.assertFalse((self.out_dir / "Lessons" / "Deleted.md").exists())

    def test_duplicate_and_unsafe_names(self):
        self.assertEqual(safe_name("a/b:c*?"), "a_b_c__")
        self.assertEqual(safe_name("   "), "Untitled")
        self.assertEqual(safe_name("point..."), "point")

        p1 = self.store.add_page(None, "")
        p2 = self.store.add_page(None, "")
        p3 = self.store.add_page(None, "a/b")
        self.store.save_blocks(p1, [Block("text", "first")])
        self.store.save_blocks(p2, [Block("text", "second")])
        self.store.save_blocks(p3, [Block("text", "third")])

        self.assertEqual(export_all(self.store, self.out_dir), 3)
        self.assertIn("first", (self.out_dir / "Untitled.md").read_text(encoding="utf-8"))
        self.assertIn("second", (self.out_dir / "Untitled (2).md").read_text(encoding="utf-8"))
        self.assertIn("third", (self.out_dir / "a_b.md").read_text(encoding="utf-8"))

    def test_exports_referenced_images(self):
        images = Images(self.store.db)
        png = b"\x89PNG\r\n\x1a\n" + b"fake_png_bytes"
        img_name = images.add(png)

        p1 = self.store.add_page(None, "Page with Image")
        self.store.save_blocks(p1, [Block("image", "Screenshot", image=img_name)])

        self.assertEqual(export_all(self.store, self.out_dir), 1)
        md = (self.out_dir / "Page with Image.md").read_text(encoding="utf-8")
        self.assertIn(f"![Screenshot](images/{img_name})", md)
        exported_img = self.out_dir / "images" / img_name
        self.assertTrue(exported_img.exists())
        self.assertEqual(exported_img.read_bytes(), png)


if __name__ == "__main__":
    unittest.main()
