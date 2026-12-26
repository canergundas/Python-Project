"""Starting the program and making demo files from the command line."""

import sqlite3
import subprocess
import unittest
from contextlib import closing

from desktop import DesktopCase, difference, small_screenshot, wait_until, wait_until_still


class ProgramTest(DesktopCase):
    def test_makes_missing_folders(self):
        self.file = self.folder / "new" / "deep" / "notes.db"
        self.start()
        self.add_page("Hello")
        self.close()
        self.assertEqual(self.titles(), ["Hello"])

    def test_default_file_is_in_home_folder(self):
        """HOME is the test's own folder here."""
        self.start_with()
        self.press("Ctrl+N")
        self.type("Hello")
        self.close()
        files = list(self.folder.glob("*/*.db"))
        self.assertEqual(len(files), 1, files)
        self.file = files[0]
        self.assertEqual(self.titles(), ["Hello"])

    def test_daily_backup(self):
        self.start()
        self.add_page("Hello")
        self.restart()
        self.close()
        backups = list(self.folder.glob("*/*.db"))
        self.assertEqual(len(backups), 1, "one backup for each day")
        with closing(sqlite3.connect(backups[0])) as db:
            self.assertEqual(db.execute("PRAGMA integrity_check").fetchone(), ("ok",))

    def test_same_file_opens_once(self):
        """A second window would overwrite the notes of the first one."""
        self.start()
        self.add_page("Hello")
        before = small_screenshot()
        second = subprocess.Popen(
            **self.python("main.py", self.file), stdout=self.log, stderr=self.log
        )
        self.addCleanup(second.wait)
        self.addCleanup(second.kill)
        # Only a small message, not a second window
        wait_until(lambda: len(difference(before, small_screenshot())) > 100, "the message")
        wait_until_still()
        self.assertLess(len(difference(before, small_screenshot())), 0.2 * len(before))
        self.bring_to_front(second)
        self.press("Enter")
        self.assertEqual(second.wait(15), 0, self.read_log())
        self.bring_to_front(self.process)
        self.press("Enter")
        self.type("still here")
        self.wait_for(lambda: self.blocks("Hello")[-1:], [("text", "still here")])
        self.close()

    def test_help(self):
        done = self.run_script("main.py", "--help")
        self.assertEqual((done.returncode, done.stderr), (0, ""))
        self.assertIn("file", done.stdout)

    def test_unknown_option(self):
        done = self.run_script("main.py", "--wrong")
        self.assertEqual(done.returncode, 2)
        self.assertIn("--wrong", done.stderr)


class DemoDataTest(DesktopCase):
    def test_demo_file(self):
        done = self.run_script("demo_data.py", self.file)
        self.assertEqual((done.returncode, done.stderr), (0, ""))
        self.assertIn(str(self.file), done.stdout)
        self.assertGreaterEqual(len(self.titles()), 5)

    def test_count(self):
        done = self.run_script("demo_data.py", "--count", 25, self.file)
        self.assertEqual((done.returncode, done.stderr), (0, ""))
        self.assertEqual(len(self.titles()), 25)

    def test_existing_file_is_not_touched(self):
        self.file.write_bytes(b"my notes")
        done = self.run_script("demo_data.py", self.file)
        self.assertEqual(done.returncode, 2)
        self.assertIn(self.file.name, done.stderr)
        self.assertEqual(self.file.read_bytes(), b"my notes")

    def test_help(self):
        done = self.run_script("demo_data.py", "--help")
        self.assertEqual(done.returncode, 0)
        self.assertIn("--count", done.stdout)


if __name__ == "__main__":
    unittest.main()
