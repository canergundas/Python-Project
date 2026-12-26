import sqlite3
import subprocess
import sys
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

from core.document import Block
from core.store import FILE_VERSION, SNIPPET, NewerFileError, Store, snippet


class TestStore(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self.db_path = str(Path(self.tmpdir.name) / "test.db")
        self.store = Store(self.db_path)

    def tearDown(self):
        self.store.close()
        self.tmpdir.cleanup()

    def test_roundtrip(self):
        page_id = self.store.add_page(None, "Turkish Notes")
        blocks = [
            Block(type="h1", text="Heading ığüşöçİ"),
            Block("todo", "inner", True, indent=1, color="red", styles="11"),
            Block(type="toggle", text="Toggle", open=False, indent=2, color="blue_back"),
            Block(type="page", text="Target Page", page=7),
            Block(type="code", text="print('ığüşöçİ')"),
        ]
        self.store.save_blocks(page_id, blocks)
        self.store.close()

        self.store = Store(self.db_path)
        self.assertEqual(self.store.pages(), [(page_id, None, "Turkish Notes", None)])
        self.assertEqual(self.store.load_blocks(page_id), blocks)

    def test_old_file(self):
        old_path = str(Path(self.tmpdir.name) / "old.db")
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
            conn.execute(
                "INSERT INTO page (id, parent_id, title, pos) VALUES (1, NULL, 'Old Page', 0)"
            )
            conn.execute(
                "INSERT INTO block (page_id, type, text, checked, pos) "
                "VALUES (1, 'todo', 'Old note', 1, 0)"
            )
        conn.close()

        migrated = Store(old_path)
        try:
            self.assertEqual(migrated.pages(), [(1, None, "Old Page", None)])
            self.assertEqual(migrated.load_blocks(1), [Block("todo", "Old note", True)])
            rich = [Block("todo", "inner", True, indent=1, color="red", styles="11")]
            migrated.save_blocks(1, rich)
            self.assertEqual(migrated.load_blocks(1), rich)
        finally:
            migrated.close()

    def test_failed_save(self):
        page_id = self.store.add_page(None, "Page")
        original = [
            Block(type="text", text="Old line 1"),
            Block(type="text", text="Old line 2"),
        ]
        self.store.save_blocks(page_id, original)

        broken = [
            Block(type="text", text="New line"),
            Block(type=None, text="Broken block"),
        ]
        with self.assertRaises(sqlite3.IntegrityError):
            self.store.save_blocks(page_id, broken)

        self.assertEqual(self.store.load_blocks(page_id), original)

    def test_tree(self):
        root = self.store.add_page(None, "Root")
        child = self.store.add_page(root, "Child")
        grandchild = self.store.add_page(child, "Grandchild")
        other = self.store.add_page(None, "Other")

        self.store.save_blocks(root, [Block(text="Root text")])
        self.store.save_blocks(child, [Block(text="Child text")])
        self.store.save_blocks(grandchild, [Block(text="Grandchild text")])
        self.store.save_blocks(other, [Block(text="Other text")])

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
        self.store.rename_page(root, "New Root")
        self.store.delete_page(root)

        self.assertEqual(self.store.pages(), [(other, None, "Other", None)])
        self.assertEqual(self.store.load_blocks(root), [])
        self.assertEqual(self.store.load_blocks(child), [])
        self.assertEqual(self.store.load_blocks(grandchild), [])
        self.assertEqual(self.store.load_blocks(other), [Block(text="Other text")])

        remaining = self.store.db.execute("SELECT COUNT(*) FROM block").fetchone()[0]
        self.assertEqual(remaining, 1)

    def test_search(self):
        physics = self.store.add_page(None, "Physics")
        self.store.save_blocks(physics, [Block(text="ISI and warmth"), Block(text="ISI again")])

        istanbul = self.store.add_page(None, "İstanbul Notes")
        self.store.save_blocks(istanbul, [Block(text="Boğaz tour")])

        percent = self.store.add_page(None, "Discount")
        self.store.save_blocks(percent, [Block(text="%50 discount started")])

        numbers = self.store.add_page(None, "Numbers")
        self.store.save_blocks(numbers, [Block(text="150 pieces")])

        empty = self.store.add_page(None, "Page without Blocks")

        self.assertEqual(self.store.search("ısı"), [(physics, "Physics")])
        self.assertEqual(self.store.search("istanbul"), [(istanbul, "İstanbul Notes")])
        self.assertEqual(self.store.search("%50"), [(percent, "Discount")])
        self.assertEqual(self.store.search(""), [])
        self.assertEqual(self.store.search("   "), [])
        self.assertEqual(self.store.search("without"), [(empty, "Page without Blocks")])
        self.assertEqual(self.store.search("missing"), [])

    def test_status(self):
        pid = self.store.add_page(None, "Task")
        self.store.set_status(pid, "In progress")
        self.store.close()

        self.store = Store(self.db_path)
        self.assertEqual(self.store.pages(), [(pid, None, "Task", "In progress")])

        self.store.set_status(pid, "Done")
        self.store.close()

        self.store = Store(self.db_path)
        self.assertEqual(self.store.pages(), [(pid, None, "Task", "Done")])

    def test_trash(self):
        root = self.store.add_page(None, "Project")
        child = self.store.add_page(root, "Task 1")
        grandchild = self.store.add_page(child, "Detail")
        other = self.store.add_page(None, "Remaining")

        self.store.save_blocks(root, [Block(text="Project summary")])
        self.store.save_blocks(child, [Block(text="Task content")])
        self.store.save_blocks(grandchild, [Block(text="Detail content")])

        self.store.trash_page(root)
        self.assertEqual(self.store.pages(), [(other, None, "Remaining", None)])
        self.assertEqual(self.store.search("Project"), [])
        self.assertEqual(self.store.search("Task"), [])
        self.assertEqual(self.store.search("Detail"), [])

        # Restore the child while its parent (root) is still in the trash -> it goes to the top
        # level
        self.store.restore_page(child)
        pages_by_id = {pid: parent for pid, parent, _, _ in self.store.pages()}
        self.assertNotIn(root, pages_by_id)
        self.assertIsNone(pages_by_id[child])
        self.assertEqual(pages_by_id[grandchild], child)
        self.assertEqual(self.store.load_blocks(child), [Block(text="Task content")])
        self.assertEqual(self.store.load_blocks(grandchild), [Block(text="Detail content")])
        self.assertEqual(self.store.search("Task"), [(child, "Task 1")])

        # Restore the root page too -> it comes back with its content
        self.store.restore_page(root)
        self.assertEqual(self.store.load_blocks(root), [Block(text="Project summary")])
        self.assertEqual(self.store.search("Project"), [(root, "Project")])

    def test_restore_keeps_separately_trashed_child(self):
        root = self.store.add_page(None, "Root")
        old_child = self.store.add_page(root, "Deleted First")
        old_grand = self.store.add_page(old_child, "Deleted First Grandchild")
        kept_child = self.store.add_page(root, "Deleted with Parent")

        self.store.trash_page(old_child)
        self.store.trash_page(root)
        self.store.restore_page(root)

        active_ids = {pid for pid, _, _, _ in self.store.pages()}
        self.assertIn(root, active_ids)
        self.assertIn(kept_child, active_ids)
        self.assertNotIn(old_child, active_ids)
        self.assertNotIn(old_grand, active_ids)

        # A child deleted separately and restored later goes back below its parent if that is
        # active
        self.store.restore_page(old_child)
        pages_by_id = {pid: parent for pid, parent, _, _ in self.store.pages()}
        self.assertEqual(pages_by_id[old_child], root)
        self.assertEqual(pages_by_id[old_grand], old_child)

    def test_duplicate(self):
        root = self.store.add_page(None, "Lesson")
        child = self.store.add_page(root, "Week 1")
        trashed = self.store.add_page(root, "Child in Trash")
        self.store.trash_page(trashed)

        b_root = [Block("h1", "Introduction", color="blue")]
        b_child = [Block("todo", "Homework", True, indent=1, styles="11")]
        self.store.save_blocks(root, b_root)
        self.store.save_blocks(child, b_child)
        self.store.set_status(root, "In progress")

        copy_id = self.store.duplicate_page(root)
        self.assertNotEqual(copy_id, root)

        pages = self.store.pages()
        by_id = {pid: (parent, title, status) for pid, parent, title, status in pages}
        self.assertEqual(by_id[copy_id], (None, "Lesson (copy)", "In progress"))
        self.assertEqual(self.store.load_blocks(copy_id), b_root)

        copied_children = [pid for pid, parent, _, _ in pages if parent == copy_id]
        self.assertEqual(len(copied_children), 1)
        self.assertEqual(by_id[copied_children[0]][1], "Week 1")
        self.assertEqual(self.store.load_blocks(copied_children[0]), b_child)

        # A change in the copy does not affect the original
        self.store.save_blocks(copy_id, [Block("text", "Changed")])
        self.assertEqual(self.store.load_blocks(root), b_root)

    def test_page_path(self):
        a = self.store.add_page(None, "Lessons")
        b = self.store.add_page(a, "Python")
        c = self.store.add_page(b, "Notes")
        self.assertEqual(
            self.store.page_path(c),
            [(a, "Lessons"), (b, "Python"), (c, "Notes")],
        )
        self.assertEqual(self.store.page_path(a), [(a, "Lessons")])
        self.assertEqual(self.store.page_path(9999), [])

    def test_favorites(self):
        p1 = self.store.add_page(None, "Important")
        p2 = self.store.add_page(None, "Normal")
        self.store.set_favorite(p1, True)
        self.assertEqual(self.store.favorites(), [(p1, "Important")])
        self.assertTrue(self.store.is_favorite(p1))
        self.assertFalse(self.store.is_favorite(p2))

        # A favorite moved to the trash leaves the list, and comes back when restored
        self.store.trash_page(p1)
        self.assertEqual(self.store.favorites(), [])
        self.store.restore_page(p1)
        self.assertEqual(self.store.favorites(), [(p1, "Important")])

        self.store.set_favorite(p1, False)
        self.assertEqual(self.store.favorites(), [])

    def test_move_before(self):
        p1 = self.store.add_page(None, "One")
        p2 = self.store.add_page(None, "Two")
        p3 = self.store.add_page(None, "Three")
        self.assertEqual([pid for pid, _, _, _ in self.store.pages()], [p1, p2, p3])

        # Move p3 before p1 -> [p3, p1, p2]
        self.store.move_page(p3, None, before_id=p1)
        self.assertEqual([pid for pid, _, _, _ in self.store.pages()], [p3, p1, p2])

        # Move p3 before p2 -> [p1, p3, p2]
        self.store.move_page(p3, None, before_id=p2)
        self.assertEqual([pid for pid, _, _, _ in self.store.pages()], [p1, p3, p2])

        # Without before_id it goes to the end -> [p1, p2, p3]
        self.store.move_page(p3, None)
        self.assertEqual([pid for pid, _, _, _ in self.store.pages()], [p1, p2, p3])

    def test_duplicate_goes_below_the_original(self):
        first, second = self.store.add_page(None, "A"), self.store.add_page(None, "B")
        copy = self.store.duplicate_page(first)
        self.assertEqual([row[0] for row in self.store.pages()], [first, copy, second])

    def test_failed_duplicate_leaves_nothing(self):
        page = self.store.add_page(None, "A")
        self.store.add_page(page, "inner")
        before = self.store.pages()

        def fail(copies):
            raise sqlite3.OperationalError("disk full")

        with self.assertRaises(sqlite3.OperationalError):
            self.store.duplicate_page(page, fail)
        self.assertEqual(self.store.pages(), before)

    def test_duplicate_links_go_to_copies(self):
        root = self.store.add_page(None, "Lesson")
        child = self.store.add_page(root, "Week 1")
        other = self.store.add_page(None, "Other")
        self.store.set_icon(root, "📚")
        self.store.save_blocks(
            root, [Block("page", "Week 1", page=child), Block("page", "Other", page=other)]
        )
        self.store.save_blocks(child, [Block("page", "Lesson", page=root)])

        copy = self.store.duplicate_page(root)
        copied_child = next(
            page_id for page_id, parent, _, _ in self.store.pages() if parent == copy
        )
        self.assertEqual([b.page for b in self.store.load_blocks(copy)], [copied_child, other])
        self.assertEqual([b.page for b in self.store.load_blocks(copied_child)], [copy])
        self.assertEqual([b.page for b in self.store.load_blocks(root)], [child, other])
        self.assertEqual(self.store.icons(), {root: "📚", copy: "📚"})

    def test_icons(self):
        page = self.store.add_page(None, "Page")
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
            old = self.store.add_page(None, "Old")
            new = self.store.add_page(None, "New")
            named = self.store.add_page(None, "Isı")
            gone = self.store.add_page(None, "Isı in trash")
            self.store.save_blocks(named, [Block(text="other")])
            self.store.save_blocks(
                old, [Block(text="nothing"), Block(text="ISI spread"), Block(text="ısı 2")]
            )
            self.store.save_blocks(new, [Block(text="ısı")])
            self.store.trash_page(gone)
        self.assertEqual(
            [row[:3] for row in self.store.find(" ısı ")],
            [(named, "Isı", ""), (new, "New", "ısı"), (old, "Old", "ISI spread")],
        )
        self.assertEqual(self.store.find("  "), [])
        self.assertEqual(self.store.find("%"), [])

    def test_snippet(self):
        self.assertEqual(snippet("short\ntext", "text"), "short text")
        text = snippet("a" * 100 + "WORD" + "b" * 100, "word")
        self.assertEqual(text, "…" + "a" * SNIPPET + "WORD" + "b" * SNIPPET + "…")

    def test_edited_changes_only_when_needed(self):
        def edited():
            return self.store.find("Page")[0][3]

        with patch("core.store.now", side_effect=["1", "2", "3", "4"]):
            page = self.store.add_page(None, "Page")
            self.store.rename_page(page, "Page")  # same title: does not count as an edit
            self.assertEqual(edited(), "1")
            self.store.rename_page(page, "Page 2")
            self.assertEqual(edited(), "3")
            self.store.save_blocks(page, [Block(text="x")])
            self.assertEqual(edited(), "4")

    def test_file_of_a_newer_program_is_not_touched(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "newer.db"
            Store(str(path)).close()
            with closing(sqlite3.connect(path)) as db:
                self.assertEqual(db.execute("PRAGMA user_version").fetchone(), (FILE_VERSION,))
                db.execute(f"PRAGMA user_version = {FILE_VERSION + 1}")
            before = path.read_bytes()
            with self.assertRaises(NewerFileError):
                Store(str(path))
            self.assertEqual(path.read_bytes(), before)

    def test_locked_file(self):
        """While another program locks the file, saving fails and the old text stays.

        Saving works after the lock is gone.
        """
        page = self.store.add_page(None, "Page")
        self.store.save_blocks(page, [Block(text="old")])
        other = sqlite3.connect(self.db_path, isolation_level=None)
        other.execute("BEGIN IMMEDIATE")
        with self.assertRaises(sqlite3.OperationalError):
            self.store.save_blocks(page, [Block(text="new")])
        other.execute("ROLLBACK")
        other.close()  # Windows does not delete an open file; tearDown deletes the folder
        self.assertEqual(self.store.load_blocks(page), [Block(text="old")])
        self.store.save_blocks(page, [Block(text="new")])
        self.assertEqual(self.store.load_blocks(page), [Block(text="new")])

    def test_killed_while_saving(self):
        """Closing in the middle of a save keeps the last saved state of the page."""
        page = self.store.add_page(None, "Page")
        self.store.save_blocks(page, [Block(text="old")])
        self.store.close()
        code = (
            "import os, sys\n"
            "from core.document import Block\n"
            "from core.store import Store\n"
            "class Killer(Block):\n"
            "    def extra(self): os._exit(9)\n"
            "Store(sys.argv[1]).save_blocks(int(sys.argv[2]), [Block(text='new'), Killer()])\n"
        )
        result = subprocess.run([sys.executable, "-c", code, self.db_path, str(page)])
        self.assertEqual(result.returncode, 9)
        self.store = Store(self.db_path)
        self.assertEqual(self.store.load_blocks(page), [Block(text="old")])


if __name__ == "__main__":
    unittest.main()
