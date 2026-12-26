import sqlite3
import unittest

from core.document import Block
from core.links import backlinks, fold


class LinksTest(unittest.TestCase):
    def test_backlinks(self):
        db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        db.execute("CREATE TABLE page (id INTEGER PRIMARY KEY, title TEXT, deleted INTEGER)")
        db.execute("CREATE TABLE block (page_id INTEGER, type TEXT, extra TEXT)")
        db.executemany(
            "INSERT INTO page VALUES (?, ?, ?)",
            [(1, "Target", 0), (2, "B", 0), (3, "A", 0), (4, "In trash", 1), (11, "C", 0)],
        )
        for page_id, target in ((2, 1), (2, 1), (3, 1), (4, 1), (1, 1), (11, 11), (11, 2)):
            db.execute(
                "INSERT INTO block VALUES (?, 'page', ?)",
                (page_id, Block("page", page=target).extra()),
            )
        db.execute("INSERT INTO block VALUES (11, 'text', '{}')")
        self.assertEqual(backlinks(db, 1), [(3, "A"), (2, "B")])
        self.assertEqual(backlinks(db, 3), [])

    def test_fold(self):
        self.assertEqual({fold(text) for text in ("ISI", "ısı", "İSİ", "isi")}, {"isi"})


if __name__ == "__main__":
    unittest.main()
