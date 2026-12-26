import os
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from core.document import Block
from core.store import SNIPPET, Store, snippet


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

    def test_duplicate(self):
        root = self.store.add_page(None, "Ders")
        child = self.store.add_page(root, "Hafta 1")
        trashed = self.store.add_page(root, "Çöpteki Alt")
        self.store.trash_page(trashed)

        b_root = [Block("h1", "Giriş", color="blue")]
        b_child = [Block("todo", "Ödev", True, indent=1, styles="11")]
        self.store.save_blocks(root, b_root)
        self.store.save_blocks(child, b_child)
        self.store.set_status(root, "Sürüyor")

        copy_id = self.store.duplicate_page(root)
        self.assertNotEqual(copy_id, root)

        pages = self.store.pages()
        by_id = {pid: (parent, title, status) for pid, parent, title, status in pages}
        self.assertEqual(by_id[copy_id], (None, "Ders (kopya)", "Sürüyor"))
        self.assertEqual(self.store.load_blocks(copy_id), b_root)

        copied_children = [pid for pid, parent, _, _ in pages if parent == copy_id]
        self.assertEqual(len(copied_children), 1)
        self.assertEqual(by_id[copied_children[0]][1], "Hafta 1")
        self.assertEqual(self.store.load_blocks(copied_children[0]), b_child)

        # Kopyada yapılan değişiklik aslı bozmaz
        self.store.save_blocks(copy_id, [Block("text", "Değişti")])
        self.assertEqual(self.store.load_blocks(root), b_root)

    def test_page_path(self):
        a = self.store.add_page(None, "Dersler")
        b = self.store.add_page(a, "Python")
        c = self.store.add_page(b, "Notlar")
        self.assertEqual(
            self.store.page_path(c),
            [(a, "Dersler"), (b, "Python"), (c, "Notlar")],
        )
        self.assertEqual(self.store.page_path(a), [(a, "Dersler")])
        self.assertEqual(self.store.page_path(9999), [])

    def test_favorites(self):
        p1 = self.store.add_page(None, "Önemli")
        p2 = self.store.add_page(None, "Normal")
        self.store.set_favorite(p1, True)
        self.assertEqual(self.store.favorites(), [(p1, "Önemli")])
        self.assertTrue(self.store.is_favorite(p1))
        self.assertFalse(self.store.is_favorite(p2))

        # Çöpe atılan favori listeden düşer, geri yüklenince geri gelir
        self.store.trash_page(p1)
        self.assertEqual(self.store.favorites(), [])
        self.store.restore_page(p1)
        self.assertEqual(self.store.favorites(), [(p1, "Önemli")])

        self.store.set_favorite(p1, False)
        self.assertEqual(self.store.favorites(), [])

    def test_move_before(self):
        p1 = self.store.add_page(None, "Bir")
        p2 = self.store.add_page(None, "İki")
        p3 = self.store.add_page(None, "Üç")
        self.assertEqual([pid for pid, _, _, _ in self.store.pages()], [p1, p2, p3])

        # p3'ü p1'in önüne al -> [p3, p1, p2]
        self.store.move_page(p3, None, before_id=p1)
        self.assertEqual([pid for pid, _, _, _ in self.store.pages()], [p3, p1, p2])

        # p3'ü p2'nin önüne al -> [p1, p3, p2]
        self.store.move_page(p3, None, before_id=p2)
        self.assertEqual([pid for pid, _, _, _ in self.store.pages()], [p1, p3, p2])

        # before_id verilmezse sona gider -> [p1, p2, p3]
        self.store.move_page(p3, None)
        self.assertEqual([pid for pid, _, _, _ in self.store.pages()], [p1, p2, p3])

    def test_duplicate_links_go_to_copies(self):
        root = self.store.add_page(None, "Ders")
        child = self.store.add_page(root, "Hafta 1")
        other = self.store.add_page(None, "Başka")
        self.store.set_icon(root, "📚")
        self.store.save_blocks(root, [Block("page", "Hafta 1", page=child), Block("page", "Başka", page=other)])
        self.store.save_blocks(child, [Block("page", "Ders", page=root)])

        copy = self.store.duplicate_page(root)
        copied_child = next(id for id, parent, _, _ in self.store.pages() if parent == copy)
        self.assertEqual([b.page for b in self.store.load_blocks(copy)], [copied_child, other])
        self.assertEqual([b.page for b in self.store.load_blocks(copied_child)], [copy])
        self.assertEqual([b.page for b in self.store.load_blocks(root)], [child, other])
        self.assertEqual(self.store.icons(), {root: "📚", copy: "📚"})

    def test_icons(self):
        page = self.store.add_page(None, "Sayfa")
        self.assertEqual(self.store.icons(), {})
        self.store.set_icon(page, "🎓")
        self.assertEqual(self.store.icons(), {page: "🎓"})
        self.store.set_icon(page, "")
        self.assertEqual(self.store.icons(), {})

    def test_recent(self):
        with patch("core.store.now", side_effect=map(str, range(100, 200))):
            a, b, c = (self.store.add_page(None, title) for title in "abc")
            for page in (a, b, a):
                self.store.mark_opened(page)
            self.assertEqual(self.store.recent(), [(a, "a"), (b, "b")])
            self.assertEqual(self.store.recent(1), [(a, "a")])
            self.store.trash_page(a)
            self.assertEqual(self.store.recent(), [(b, "b")])

    def test_find(self):
        with patch("core.store.now", side_effect=map(str, range(100, 200))):
            old = self.store.add_page(None, "Eski")
            new = self.store.add_page(None, "Yeni")
            named = self.store.add_page(None, "Isı")
            gone = self.store.add_page(None, "Isı çöpte")
            self.store.save_blocks(named, [Block(text="başka")])
            self.store.save_blocks(old, [Block(text="boş"), Block(text="ISI yayılımı"), Block(text="ısı 2")])
            self.store.save_blocks(new, [Block(text="ısı")])
            self.store.trash_page(gone)
        self.assertEqual([row[:3] for row in self.store.find(" ısı ")],
                         [(named, "Isı", ""), (new, "Yeni", "ısı"), (old, "Eski", "ISI yayılımı")])
        self.assertEqual(self.store.find("  "), [])
        self.assertEqual(self.store.find("%"), [])

    def test_snippet(self):
        self.assertEqual(snippet("kısa\nyazı", "yazi"), "kısa yazı")
        text = snippet("a" * 100 + "BUL" + "b" * 100, "bul")
        self.assertEqual(text, "…" + "a" * SNIPPET + "BUL" + "b" * SNIPPET + "…")

    def test_edited_changes_only_when_needed(self):
        def edited():
            return self.store.find("Sayfa")[0][3]
        with patch("core.store.now", side_effect=["1", "2", "3", "4"]):
            page = self.store.add_page(None, "Sayfa")
            self.store.rename_page(page, "Sayfa")    # ad aynı: düzenleme sayılmaz
            self.assertEqual(edited(), "1")
            self.store.rename_page(page, "Sayfa 2")
            self.assertEqual(edited(), "3")
            self.store.save_blocks(page, [Block(text="x")])
            self.assertEqual(edited(), "4")

    def test_locked_file(self):
        """Dosyayı başka bir program kilitlerse kayıt hata verir, eski yazı durur, kilit kalkınca kayıt olur."""
        page = self.store.add_page(None, "Sayfa")
        self.store.save_blocks(page, [Block(text="eski")])
        other = sqlite3.connect(self.db_path, isolation_level=None)
        other.execute("BEGIN IMMEDIATE")
        with self.assertRaises(sqlite3.OperationalError):
            self.store.save_blocks(page, [Block(text="yeni")])
        other.execute("ROLLBACK")
        other.close()    # Windows açık dosyayı sildirmez; tearDown klasörü siliyor
        self.assertEqual(self.store.load_blocks(page), [Block(text="eski")])
        self.store.save_blocks(page, [Block(text="yeni")])
        self.assertEqual(self.store.load_blocks(page), [Block(text="yeni")])

    def test_killed_while_saving(self):
        """Program kaydın ortasında kapanırsa sayfanın son kayıtlı hâli durur."""
        page = self.store.add_page(None, "Sayfa")
        self.store.save_blocks(page, [Block(text="eski")])
        self.store.close()
        code = (
            "import os, sys\n"
            "from core.document import Block\n"
            "from core.store import Store\n"
            "class Killer(Block):\n"
            "    def extra(self): os._exit(9)\n"
            "Store(sys.argv[1]).save_blocks(int(sys.argv[2]), [Block(text='yeni'), Killer()])\n"
        )
        result = subprocess.run([sys.executable, "-c", code, self.db_path, str(page)])
        self.assertEqual(result.returncode, 9)
        self.store = Store(self.db_path)
        self.assertEqual(self.store.load_blocks(page), [Block(text="eski")])


if __name__ == "__main__":
    unittest.main()
