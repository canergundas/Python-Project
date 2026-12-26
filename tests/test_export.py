import os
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
        self.db_path = os.path.join(self.tmpdir.name, "notes.db")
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
        root = self.store.add_page(None, "Dersler")
        child = self.store.add_page(root, "Python 101")
        grand = self.store.add_page(child, "Hafta 1")
        trashed = self.store.add_page(root, "Silinen")

        self.store.save_blocks(root, [Block("text", "Ana not ığüşöçİ")])
        self.store.save_blocks(child, [Block("todo", "Ödev", True)])
        self.store.save_blocks(grand, [Block("h2", "Giriş")])
        self.store.trash_page(trashed)

        count = export_all(self.store, self.out_dir)
        self.assertEqual(count, 3)

        root_md = (self.out_dir / "Dersler.md").read_text(encoding="utf-8")
        child_md = (self.out_dir / "Dersler" / "Python 101.md").read_text(encoding="utf-8")
        grand_md = (self.out_dir / "Dersler" / "Python 101" / "Hafta 1.md").read_text(encoding="utf-8")

        self.assertIn("Ana not ığüşöçİ", root_md)
        self.assertIn("- [x] Ödev", child_md)
        self.assertIn("## Giriş", grand_md)
        self.assertFalse((self.out_dir / "Dersler" / "Silinen.md").exists())

    def test_duplicate_and_unsafe_names(self):
        self.assertEqual(safe_name("a/b:c*?"), "a_b_c__")
        self.assertEqual(safe_name("   "), "Adsız")
        self.assertEqual(safe_name("nokta..."), "nokta")

        p1 = self.store.add_page(None, "")
        p2 = self.store.add_page(None, "")
        p3 = self.store.add_page(None, "a/b")
        self.store.save_blocks(p1, [Block("text", "birinci")])
        self.store.save_blocks(p2, [Block("text", "ikinci")])
        self.store.save_blocks(p3, [Block("text", "ucuncu")])

        self.assertEqual(export_all(self.store, self.out_dir), 3)
        self.assertIn("birinci", (self.out_dir / "Adsız.md").read_text(encoding="utf-8"))
        self.assertIn("ikinci", (self.out_dir / "Adsız (2).md").read_text(encoding="utf-8"))
        self.assertIn("ucuncu", (self.out_dir / "a_b.md").read_text(encoding="utf-8"))

    def test_exports_referenced_images(self):
        images = Images(self.store.db)
        png = b"\x89PNG\r\n\x1a\n" + b"sahte_png_verisi"
        img_name = images.add(png)

        p1 = self.store.add_page(None, "Görselli Sayfa")
        self.store.save_blocks(p1, [Block("image", "Ekran görüntüsü", image=img_name)])

        self.assertEqual(export_all(self.store, self.out_dir), 1)
        md = (self.out_dir / "Görselli Sayfa.md").read_text(encoding="utf-8")
        self.assertIn(f"![Ekran görüntüsü](images/{img_name})", md)
        exported_img = self.out_dir / "images" / img_name
        self.assertTrue(exported_img.exists())
        self.assertEqual(exported_img.read_bytes(), png)


if __name__ == "__main__":
    unittest.main()
