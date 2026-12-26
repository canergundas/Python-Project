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
        self.folder = Path(folder.name) / "yedekler"
        self.store = Store(":memory:")
        self.addCleanup(self.store.close)

    def test_backup_opens(self):
        page = self.store.add_page(None, "Sayfa")
        self.store.save_blocks(page, [Block(text="ığüşöç")])
        path = daily_backup(self.store.db, self.folder)
        copy = Store(path)
        self.addCleanup(copy.close)
        self.assertEqual(copy.load_blocks(page), [Block(text="ığüşöç")])

    def test_once_a_day_and_oldest_deleted(self):
        first = date(2026, 12, 28)
        other = self.folder / "notlar-onemli.db"    # bizim adlandırmadığımız dosyaya dokunulmaz
        self.folder.mkdir()
        other.write_text("")
        for n in range(KEEP + 2):
            self.assertIsNotNone(daily_backup(self.store.db, self.folder, first + timedelta(days=n)))
            self.assertIsNone(daily_backup(self.store.db, self.folder, first + timedelta(days=n)))
        days = [f"notlar-{first + timedelta(days=n)}.db" for n in range(2, KEEP + 2)]
        self.assertEqual(sorted(path.name for path in self.folder.iterdir()), sorted(days + [other.name]))

    def test_unfinished_copy_is_replaced(self):
        self.folder.mkdir()
        (self.folder / "notlar-2026-12-28.yarim").write_text("bozuk")
        path = daily_backup(self.store.db, self.folder, date(2026, 12, 28))
        self.assertEqual(list(self.folder.iterdir()), [path])


if __name__ == "__main__":
    unittest.main()
