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
            Block("todo", "iç", True, indent=1, color="red", styles="11"),
            Block(type="toggle", text="Açılır", open=False, indent=2, color="blue_back"),
            Block(type="page", text="Hedef Sayfa", page=7),
            Block(type="code", text="print('ığüşöçİ')"),
        ]
        self.store.save_blocks(page_id, blocks)
        self.store.close()

        self.store = Store(self.db_path)
        self.assertEqual(self.store.pages(), [(page_id, None, "Türkçe Notlar", None)])
        self.assertEqual(self.store.load_blocks(page_id), blocks)

    def test_old_file(self):
        old_path = os.path.join(self.tmpdir.name, "old.db")
        conn = sqlite3.connect(old_path)
        with conn:
            conn.execute(
                "CREATE TABLE page ("
                "id INTEGER PRIMARY KEY, "
                "parent_id INTEGER REFERENCES page(id) ON DELETE CASCADE, "
                "title TEXT NOT NULL DEFAULT '', "
                "pos INTEGER NOT NULL DEFAULT 0, "
                "status TEXT, "
                "deleted INTEGER NOT NULL DEFAULT 0)"
            )
            conn.execute(
                "CREATE TABLE block ("
                "id INTEGER PRIMARY KEY, "
                "page_id INTEGER NOT NULL REFERENCES page(id) ON DELETE CASCADE, "
                "type TEXT NOT NULL, "
                "text TEXT NOT NULL DEFAULT '', "
                "checked INTEGER NOT NULL DEFAULT 0, "
                "pos INTEGER NOT NULL)"
            )
            conn.execute("INSERT INTO page (id, parent_id, title, pos) VALUES (1, NULL, 'Eski Sayfa', 0)")
            conn.execute("INSERT INTO block (page_id, type, text, checked, pos) VALUES (1, 'todo', 'Eski not', 1, 0)")
        conn.close()

        migrated = Store(old_path)
        try:
            self.assertEqual(migrated.pages(), [(1, None, "Eski Sayfa", None)])
            self.assertEqual(migrated.load_blocks(1), [Block("todo", "Eski not", True)])
            rich = [Block("todo", "iç", True, indent=1, color="red", styles="11")]
            migrated.save_blocks(1, rich)
            self.assertEqual(migrated.load_blocks(1), rich)
        finally:
            migrated.close()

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

    def test_restore_keeps_separately_trashed_child(self):
        root = self.store.add_page(None, "Kök")
        old_child = self.store.add_page(root, "Önce Silinen")
        old_grand = self.store.add_page(old_child, "Önce Silinen Torun")
        kept_child = self.store.add_page(root, "Üstle Silinen")

        self.store.trash_page(old_child)
        self.store.trash_page(root)
        self.store.restore_page(root)

        active_ids = {pid for pid, _, _, _ in self.store.pages()}
        self.assertIn(root, active_ids)
        self.assertIn(kept_child, active_ids)
        self.assertNotIn(old_child, active_ids)
        self.assertNotIn(old_grand, active_ids)

        # Ayrıca silinen alt sayfa sonradan geri yüklenince aktif olan üstünün altına döner
        self.store.restore_page(old_child)
        pages_by_id = {pid: parent for pid, parent, _, _ in self.store.pages()}
        self.assertEqual(pages_by_id[old_child], root)
        self.assertEqual(pages_by_id[old_grand], old_child)


if __name__ == "__main__":
    unittest.main()
