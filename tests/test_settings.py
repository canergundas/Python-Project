import sqlite3
import unittest

from core.settings import Settings


class SettingsTest(unittest.TestCase):
    def test_get_and_set(self):
        db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        settings = Settings(db)
        self.assertEqual(settings.get("theme", "dark"), "dark")
        settings.set("theme", "light")
        settings.set("open", [["Private", None], ["Private", 3]])
        settings.set("theme", "dark")
        again = Settings(db)  # the values are still there when opened again
        self.assertEqual(
            (again.get("theme", ""), again.get("open", [])),
            ("dark", [["Private", None], ["Private", 3]]),
        )


if __name__ == "__main__":
    unittest.main()
