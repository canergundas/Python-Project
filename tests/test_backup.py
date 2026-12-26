import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

from core.backup import KEEP, daily_backup
from core.document import Block
from core.store import Store


class BackupTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name) / "backups"
        self.store = Store(":memory:")
        self.addCleanup(self.store.close)

    def test_backup_opens(self):
        page = self.store.add_page(None, "Page")
        self.store.save_blocks(page, [Block(text="ığüşöç")])
        path = daily_backup(self.store.db, self.folder)
        copy = Store(path)
        self.addCleanup(copy.close)
        self.assertEqual(copy.load_blocks(page), [Block(text="ığüşöç")])

    def test_once_a_day_and_oldest_deleted(self):
        first = date(2026, 12, 28)
        other = self.folder / "notes-important.db"  # a file that we did not name is not touched
        self.folder.mkdir()
        other.write_text("")
        for n in range(KEEP + 2):
            self.assertIsNotNone(
                daily_backup(self.store.db, self.folder, first + timedelta(days=n))
            )
            self.assertIsNone(daily_backup(self.store.db, self.folder, first + timedelta(days=n)))
        days = [f"notes-{first + timedelta(days=n)}.db" for n in range(2, KEEP + 2)]
        self.assertEqual(
            sorted(path.name for path in self.folder.iterdir()), sorted(days + [other.name])
        )

    def test_unfinished_copy_is_replaced(self):
        self.folder.mkdir()
        (self.folder / "notes-2026-12-28.partial").write_text("damaged")
        path = daily_backup(self.store.db, self.folder, date(2026, 12, 28))
        self.assertEqual(list(self.folder.iterdir()), [path])


if __name__ == "__main__":
    unittest.main()
