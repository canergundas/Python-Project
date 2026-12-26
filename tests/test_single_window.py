import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import wx

from ui.single_window import claim_notes

app = wx.GetApp() or wx.App()
ROOT = Path(__file__).resolve().parent.parent
OTHER_PROGRAM = """
import sys
from pathlib import Path
import wx
from ui.single_window import claim_notes
app = wx.App()
mark = claim_notes(Path(sys.argv[1]))
print("free" if mark else "taken")
"""


class SingleWindowTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)

    def ask_other_program(self, path):
        done = subprocess.run(
            [sys.executable, "-c", OTHER_PROGRAM, path],
            cwd=ROOT,
            capture_output=True,
            encoding="utf-8",
            timeout=60,
        )
        return done.stdout.strip() or done.stderr

    def test_second_program_cannot_have_the_same_file(self):
        mark = claim_notes(self.folder / "notes.db")
        self.assertTrue(mark)
        self.assertEqual(self.ask_other_program(self.folder / "notes.db"), "taken")
        same_file = self.folder / "missing" / ".." / "notes.db"
        self.assertEqual(self.ask_other_program(same_file), "taken")
        self.assertEqual(self.ask_other_program(self.folder / "other.db"), "free")
        del mark
        self.assertEqual(self.ask_other_program(self.folder / "notes.db"), "free")


if __name__ == "__main__":
    unittest.main()
