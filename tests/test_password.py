"""Tests for per-page password locking in core/password.py and export filtering."""

import tempfile
import unittest
from pathlib import Path

from core.document import Block
from core.export import export_all
from core.password import PasswordStore
from core.store import Store


class PasswordStoreTest(unittest.TestCase):
    def setUp(self):
        self.store = Store(":memory:")
        self.addCleanup(self.store.close)
        self.locks = PasswordStore(self.store, iterations=1_000)
        self.parent = self.store.add_page(None, "Private")
        self.child = self.store.add_page(self.parent, "Diary")
        self.grand = self.store.add_page(self.child, "Today")
        self.other = self.store.add_page(None, "Public")
        for page_id, text in (
            (self.parent, "parent secret"),
            (self.child, "child secret"),
            (self.grand, "grand secret"),
            (self.other, "public note"),
        ):
            self.store.save_blocks(page_id, [Block(text=text)])

    def test_set_verify_unlock_and_lock(self):
        self.locks.set_password(self.parent, "s3cr3t")
        self.assertTrue(self.locks.is_protected(self.parent))
        self.assertTrue(self.locks.is_locked(self.parent))
        self.assertFalse(self.locks.is_unlocked(self.parent))
        self.assertFalse(self.locks.verify(self.parent, "wrong"))
        self.assertFalse(self.locks.unlock(self.parent, "wrong"))
        self.assertTrue(self.locks.unlock(self.parent, "s3cr3t"))
        self.assertTrue(self.locks.is_unlocked(self.parent))
        self.assertFalse(self.locks.is_locked(self.parent))
        self.locks.lock(self.parent)
        self.assertTrue(self.locks.is_locked(self.parent))
        self.locks.unlock(self.parent, "s3cr3t")
        self.locks.lock_all()
        self.assertEqual(self.locks.unlocked_ids(), set())

    def test_validation_errors(self):
        with self.assertRaises(ValueError):
            self.locks.set_password(self.parent, "")
        self.locks.set_password(self.parent, "first")
        with self.assertRaises(ValueError):
            self.locks.set_password(self.parent, "second")
        with self.assertRaises(ValueError):
            self.locks.change_password(self.parent, "first", "")
        with self.assertRaises(ValueError):
            self.locks.change_password(self.parent, "wrong", "new")
        with self.assertRaises(ValueError):
            self.locks.remove_password(self.parent, "wrong")
        self.assertFalse(self.locks.verify(self.other, "anything"))

    def test_change_and_remove_password(self):
        self.locks.set_password(self.parent, "old")
        self.locks.unlock(self.parent, "old")
        self.locks.change_password(self.parent, "old", "new")
        self.assertTrue(self.locks.is_unlocked(self.parent))
        self.assertFalse(self.locks.verify(self.parent, "old"))
        self.assertTrue(self.locks.verify(self.parent, "new"))
        self.locks.remove_password(self.parent, "new")
        self.assertFalse(self.locks.is_protected(self.parent))
        self.assertEqual(self.locks.protected_ids(), set())

    def test_parent_locks_subpages_and_nested_locks(self):
        self.locks.set_password(self.parent, "outer")
        self.locks.set_password(self.child, "inner")
        self.assertEqual(self.locks.locked_ancestor(self.parent), self.parent)
        self.assertEqual(self.locks.locked_ancestor(self.child), self.parent)
        self.assertEqual(self.locks.locked_ancestor(self.grand), self.parent)
        self.assertIsNone(self.locks.locked_ancestor(self.other))
        self.assertEqual(self.locks.protected_ancestor(self.grand), self.child)
        self.assertEqual(self.locks.protected_ancestor(self.parent), self.parent)
        self.assertIsNone(self.locks.protected_ancestor(self.other))
        self.assertTrue(self.locks.has_locked_in_subtree(self.parent))

        self.assertTrue(self.locks.unlock(self.parent, "outer"))
        self.assertIsNone(self.locks.locked_ancestor(self.parent))
        self.assertEqual(self.locks.locked_ancestor(self.child), self.child)
        self.assertEqual(self.locks.locked_ancestor(self.grand), self.child)
        self.assertTrue(self.locks.has_locked_in_subtree(self.parent))

        self.assertTrue(self.locks.unlock(self.child, "inner"))
        self.assertIsNone(self.locks.locked_ancestor(self.grand))
        self.assertFalse(self.locks.has_locked_in_subtree(self.parent))

    def test_duplicate_and_delete_cascade(self):
        self.locks.set_password(self.parent, "secret")
        self.locks.unlock(self.parent, "secret")
        copy_id = self.store.duplicate_page(self.parent, self.locks.copy)
        self.assertTrue(self.locks.is_protected(copy_id))
        self.assertTrue(self.locks.is_unlocked(copy_id))
        self.assertTrue(self.locks.verify(copy_id, "secret"))
        self.store.delete_page(copy_id)
        self.assertFalse(self.locks.is_protected(copy_id))
        self.assertNotIn(copy_id, self.locks.protected_ids())

    def test_export_skips_locked_subtrees(self):
        self.locks.set_password(self.parent, "secret")
        with tempfile.TemporaryDirectory() as folder:
            out_dir = Path(folder) / "locked"
            count = export_all(self.store, out_dir, self.locks)
            self.assertEqual(count, 1)
            self.assertTrue((out_dir / "Public.md").exists())
            self.assertFalse((out_dir / "Private.md").exists())

            self.locks.unlock(self.parent, "secret")
            out_open = Path(folder) / "unlocked"
            self.assertEqual(export_all(self.store, out_open, self.locks), 4)
            self.assertTrue((out_open / "Private.md").exists())
            self.assertTrue((out_open / "Private" / "Diary" / "Today.md").exists())


class OldLockTableTest(unittest.TestCase):
    """A notes file used with the unmerged feat/page-passwords branch has its own page_lock."""

    def test_old_table_is_left_alone(self):
        store = Store(":memory:")
        self.addCleanup(store.close)
        page_id = store.add_page(None, "Old")
        with store.db:
            store.db.execute(
                "CREATE TABLE page_lock (page_id INTEGER PRIMARY KEY, salt TEXT NOT NULL, "
                "verifier TEXT NOT NULL, iterations INTEGER NOT NULL, "
                "payload TEXT NOT NULL DEFAULT '', images TEXT NOT NULL DEFAULT '')"
            )
            store.db.execute(
                "INSERT INTO page_lock VALUES (?, 'salt', 'verifier', 1, 'enc1:data', '')",
                (page_id,),
            )
        locks = PasswordStore(store, iterations=1_000)
        self.assertFalse(locks.is_locked(page_id))
        locks.set_password(page_id, "new")
        self.assertTrue(locks.unlock(page_id, "new"))
        old = store.db.execute("SELECT payload FROM page_lock").fetchall()
        self.assertEqual(old, [("enc1:data",)])  # the old encrypted note is not touched


if __name__ == "__main__":
    unittest.main()
