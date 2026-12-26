import tempfile
import unittest
from pathlib import Path

from core.document import Block
from core.notes_file import default_notes_file
from core.store import Store


class DefaultNotesFileTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.home = Path(folder.name)
        self.new = self.home / "NotionClone" / "notes.db"
        self.old = self.home / "NotionKlon" / "notlar.db"

    def write_notes(self, path):
        path.parent.mkdir()
        store = Store(str(path))
        page_id = store.add_page(None, "Kept")
        store.save_blocks(page_id, [Block(text="still here")])
        store.close()
        return page_id

    def test_first_start_uses_the_new_name(self):
        self.assertEqual(default_notes_file(self.home), self.new)

    def test_notes_of_the_turkish_version_still_open(self):
        page_id = self.write_notes(self.old)
        path = default_notes_file(self.home)
        self.assertEqual(path, self.old)
        store = Store(str(path))
        self.addCleanup(store.close)
        self.assertEqual(store.load_blocks(page_id), [Block(text="still here")])

    def test_new_file_wins_when_both_exist(self):
        self.write_notes(self.old)
        self.write_notes(self.new)
        self.assertEqual(default_notes_file(self.home), self.new)


if __name__ == "__main__":
    unittest.main()
