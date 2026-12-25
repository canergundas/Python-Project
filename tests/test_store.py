import os
import sqlite3
import tempfile
import unittest

from core.document import Block
from core.store import Store


class TestStore(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.tmpdir.name, "test.db")
        self.store = Store(self.db_path)

    def tearDown(self):
        self.store.close()
        self.tmpdir.cleanup()

    def test_roundtrip(self):
        page_id = self.store.add_page(None, "Türkçe Notlar")
        blocks = [
            Block(type="h1", text="Başlık ığüşöçİ"),
            Block(type="todo", text="Görev 1", checked=True),
            Block(type="todo", text="Görev 2", checked=False),
            Block(type="code", text="print('ığüşöçİ')"),
            Block("todo", "iç", True, indent=1, color="red", styles="11"),
        ]
        self.store.save_blocks(page_id, blocks)
        self.store.close()

        self.store = Store(self.db_path)
        self.assertEqual(self.store.pages(), [(page_id, None, "Türkçe Notlar", None)])
        self.assertEqual(self.store.load_blocks(page_id), blocks)

    def test_failed_save(self):
        page_id = self.store.add_page(None, "Sayfa")
        original = [
            Block(type="text", text="Eski satır 1"),
            Block(type="text", text="Eski satır 2"),
        ]
        self.store.save_blocks(page_id, original)

        broken = [
            Block(type="text", text="Yeni satır"),
            Block(type=None, text="Hatalı blok"),
        ]
        with self.assertRaises(sqlite3.IntegrityError):
            self.store.save_blocks(page_id, broken)

        self.assertEqual(self.store.load_blocks(page_id), original)

    def test_tree(self):
        root = self.store.add_page(None, "Kök")
        child = self.store.add_page(root, "Alt")
        grandchild = self.store.add_page(child, "Torun")
        other = self.store.add_page(None, "Diğer")

        self.store.save_blocks(root, [Block(text="Kök metni")])
        self.store.save_blocks(child, [Block(text="Alt metni")])
        self.store.save_blocks(grandchild, [Block(text="Torun metni")])
        self.store.save_blocks(other, [Block(text="Diğer metni")])

        with self.assertRaises(ValueError):
            self.store.move_page(root, root)
        with self.assertRaises(ValueError):
            self.store.move_page(root, child)
        with self.assertRaises(ValueError):
            self.store.move_page(root, grandchild)

        self.store.move_page(grandchild, other)
        pages_by_id = {pid: parent for pid, parent, _, _ in self.store.pages()}
        self.assertEqual(pages_by_id[grandchild], other)

        self.store.move_page(grandchild, child)
        self.store.rename_page(root, "Yeni Kök")
        self.store.delete_page(root)

        self.assertEqual(self.store.pages(), [(other, None, "Diğer", None)])
        self.assertEqual(self.store.load_blocks(root), [])
        self.assertEqual(self.store.load_blocks(child), [])
        self.assertEqual(self.store.load_blocks(grandchild), [])
        self.assertEqual(self.store.load_blocks(other), [Block(text="Diğer metni")])

        remaining = self.store.db.execute("SELECT COUNT(*) FROM block").fetchone()[0]
        self.assertEqual(remaining, 1)

    def test_search(self):
        p_isi = self.store.add_page(None, "Fizik")
        self.store.save_blocks(p_isi, [Block(text="ISI ve sıcaklık"), Block(text="ISI tekrar")])

        p_ist = self.store.add_page(None, "İstanbul Notları")
        self.store.save_blocks(p_ist, [Block(text="Boğaz turu")])

        p_pct = self.store.add_page(None, "İndirim")
        self.store.save_blocks(p_pct, [Block(text="%50 indirim başladı")])

        p_150 = self.store.add_page(None, "Sayılar")
        self.store.save_blocks(p_150, [Block(text="150 adet")])

        p_empty = self.store.add_page(None, "Bloksuz Sayfa")

        self.assertEqual(self.store.search("ısı"), [(p_isi, "Fizik")])
        self.assertEqual(self.store.search("istanbul"), [(p_ist, "İstanbul Notları")])
        self.assertEqual(self.store.search("%50"), [(p_pct, "İndirim")])
        self.assertEqual(self.store.search(""), [])
        self.assertEqual(self.store.search("   "), [])
        self.assertEqual(self.store.search("bloksuz"), [(p_empty, "Bloksuz Sayfa")])
        self.assertEqual(self.store.search("olmayan"), [])

    def test_status(self):
        pid = self.store.add_page(None, "Görev")
        self.store.set_status(pid, "Sürüyor")
        self.store.close()

        self.store = Store(self.db_path)
        self.assertEqual(self.store.pages(), [(pid, None, "Görev", "Sürüyor")])

        self.store.set_status(pid, "Bitti")
        self.store.close()

        self.store = Store(self.db_path)
        self.assertEqual(self.store.pages(), [(pid, None, "Görev", "Bitti")])

    def test_trash(self):
        root = self.store.add_page(None, "Proje")
        child = self.store.add_page(root, "Görev 1")
        grandchild = self.store.add_page(child, "Detay")
        other = self.store.add_page(None, "Kalan")

        self.store.save_blocks(root, [Block(text="Proje özeti")])
        self.store.save_blocks(child, [Block(text="Görev içeriği")])
        self.store.save_blocks(grandchild, [Block(text="Detay içeriği")])

        self.store.trash_page(root)
        self.assertEqual(self.store.pages(), [(other, None, "Kalan", None)])
        self.assertEqual(self.store.search("Proje"), [])
        self.assertEqual(self.store.search("Görev"), [])
        self.assertEqual(self.store.search("Detay"), [])

        # Üst sayfası (root) hâlâ çöpteyken alt sayfayı (child) geri yükle -> en üste gelir
        self.store.restore_page(child)
        pages_by_id = {pid: parent for pid, parent, _, _ in self.store.pages()}
        self.assertNotIn(root, pages_by_id)
        self.assertIsNone(pages_by_id[child])
        self.assertEqual(pages_by_id[grandchild], child)
        self.assertEqual(self.store.load_blocks(child), [Block(text="Görev içeriği")])
        self.assertEqual(self.store.load_blocks(grandchild), [Block(text="Detay içeriği")])
        self.assertEqual(self.store.search("Görev"), [(child, "Görev 1")])

        # Kök sayfayı da geri yükle -> içeriğiyle geri gelir
        self.store.restore_page(root)
        self.assertEqual(self.store.load_blocks(root), [Block(text="Proje özeti")])
        self.assertEqual(self.store.search("Proje"), [(root, "Proje")])

    def test_restore_keeps_separately_trashed(self):
        root = self.store.add_page(None, "Üst")
        first = self.store.add_page(root, "Önce silinen")
        second = self.store.add_page(root, "Birlikte silinen")
        self.store.trash_page(first)
        self.store.trash_page(root)
        self.store.restore_page(root)
        self.assertEqual([row[0] for row in self.store.pages()], [root, second])
        self.assertEqual([row[0] for row in self.store.trashed_pages()], [first])

        self.store.restore_page(first)
        self.assertIn((first, root, "Önce silinen", None), self.store.pages())

    def test_move_before(self):
        a, b, c = (self.store.add_page(None, title) for title in "abc")
        self.store.move_page(c, None, a)
        self.assertEqual([row[0] for row in self.store.pages()], [c, a, b])
        self.store.move_page(a, b)
        self.store.move_page(c, b, a)
        self.assertEqual([row[:2] for row in self.store.pages() if row[1] == b], [(c, b), (a, b)])

    def test_favorites(self):
        a, b = (self.store.add_page(None, title) for title in "ab")
        self.store.set_favorite(b, True)
        self.assertEqual(self.store.favorites(), [(b, "b")])
        self.store.trash_page(b)
        self.assertEqual(self.store.favorites(), [])
        self.store.restore_page(b)
        self.store.set_favorite(b, False)
        self.assertEqual(self.store.favorites(), [])

    def test_old_file(self):
        """extra ve favorite sütunları yokken yazılmış dosya açılır, notlar durur."""
        path = os.path.join(self.tmpdir.name, "old.db")
        db = sqlite3.connect(path)
        db.executescript("""
            CREATE TABLE page (id INTEGER PRIMARY KEY, parent_id INTEGER REFERENCES page(id) ON DELETE CASCADE,
                title TEXT NOT NULL DEFAULT '', pos INTEGER NOT NULL DEFAULT 0, status TEXT,
                deleted INTEGER NOT NULL DEFAULT 0);
            CREATE TABLE block (id INTEGER PRIMARY KEY, page_id INTEGER NOT NULL REFERENCES page(id) ON DELETE CASCADE,
                type TEXT NOT NULL, text TEXT NOT NULL DEFAULT '', checked INTEGER NOT NULL DEFAULT 0, pos INTEGER NOT NULL);
            INSERT INTO page (id, title) VALUES (1, 'Eski');
            INSERT INTO page (id, title, deleted) VALUES (2, 'Çöpteki', 1);
            INSERT INTO block (page_id, type, text, checked, pos) VALUES (1, 'todo', 'not', 1, 0);
        """)
        db.close()
        for _ in range(2):    # ikinci açılışta sütunlar zaten var
            old = Store(path)
            self.assertEqual(old.load_blocks(1), [Block("todo", "not", True)])
            old.close()
        old = Store(path)
        self.assertEqual(old.favorites(), [])
        old.restore_page(2)
        self.assertEqual(len(old.pages()), 2)
        old.close()


if __name__ == "__main__":
    unittest.main()
