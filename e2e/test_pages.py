"""Pages: saving, nesting, search, trash and what the program remembers."""

import unittest

from desktop import DesktopCase


class PagesTest(DesktopCase):
    def test_text_is_kept_after_restart(self):
        self.start()
        self.add_page("Diary", "Monday")
        self.press("Enter")
        self.type("Tuesday")  # closed before the automatic save
        self.restart()
        self.assertEqual(self.blocks("Diary"), [("text", "Monday"), ("text", "Tuesday")])
        self.assertEqual(self.titles(), ["Diary"])
        self.close()
        self.assertEqual(self.blocks("Diary"), [("text", "Monday"), ("text", "Tuesday")])

    def test_page_inside_page(self):
        self.start()
        self.add_page("School")
        self.press("Ctrl+Shift+N")
        self.type("Python")
        self.wait_for(
            lambda: self.query(
                "SELECT child.title, parent.title FROM page child "
                "JOIN page parent ON child.parent_id = parent.id"
            ),
            [("Python", "School")],
        )
        self.close()

    def test_search_opens_page(self):
        self.start()
        self.add_page("Recipes", "Lentil soup")
        self.add_page("Work", "Meeting at ten")
        self.press("Ctrl+K")
        self.type("lentil")
        self.press("Enter")
        self.wait_for(self.open_page, "Recipes")
        self.close()

    def test_search_knows_turkish_letters(self):
        self.assertEqual(self.run_script("demo_data.py", self.file).returncode, 0)
        self.start()
        self.press("Ctrl+K")
        self.type("istanbul travel")
        self.press("Enter")
        self.wait_for(
            self.open_page, self.query("SELECT title FROM page WHERE title LIKE '%stanbul%'")[0][0]
        )
        self.close()

    def test_back_and_forward(self):
        self.start()
        self.add_page("First")
        self.add_page("Second")
        self.press("Alt+Left")
        self.wait_for(self.open_page, "First")
        self.press("Alt+Right")
        self.wait_for(self.open_page, "Second")
        self.press("Alt+Left")
        self.wait_for(self.open_page, "First")
        self.restart()  # opens the page that was on the screen
        self.wait_for(
            lambda: self.setting("page"),
            self.query("SELECT id FROM page WHERE title = 'First'")[0][0],
        )
        self.close()

    def test_click_opens_page(self):
        self.start()
        self.add_page("First")
        self.add_page("Second")
        self.click_page(0)
        self.wait_for(self.open_page, "First")
        self.close()

    def test_rename_in_sidebar(self):
        self.start()
        self.add_page("Old name")
        self.click_page(0)
        self.press("F2")
        self.press("Ctrl+A")
        self.type("New name")
        self.press("Enter")
        self.wait_for(self.titles, ["New name"])
        self.close()

    def test_trash_and_restore(self):
        self.start()
        self.add_page("Keep")
        self.add_page("Remove")
        self.click_page(1)
        self.press("Delete")
        self.press("Enter")  # the question starts on "cancel"
        self.assertEqual(self.titles(), ["Keep", "Remove"])
        self.press("Delete")
        self.press("Tab")
        self.press("Enter")
        self.wait_for(self.titles, ["Keep"])
        self.click_trash()
        self.press("Enter")
        self.wait_for(self.titles, ["Keep", "Remove"])
        self.press("Escape")  # the trash stays open for more pages
        self.close()

    def test_theme_is_remembered(self):
        self.start()
        self.press("Ctrl+Shift+L")
        self.wait_for(lambda: self.setting("theme"), "light")
        self.restart()
        self.assertEqual(self.setting("theme"), "light")
        self.close()

    def test_theme_keeps_undo(self):
        self.start()
        self.add_page("Draft", "one")
        self.press("Ctrl+Shift+1")
        self.wait_for(lambda: self.blocks("Draft"), [("h1", "one")])
        self.press("Ctrl+Shift+L")
        self.wait_for(lambda: self.setting("theme"), "light")
        self.press("Ctrl+Z")
        self.wait_for(lambda: self.blocks("Draft"), [("text", "one")])
        self.close()

    def test_every_demo_page_opens(self):
        """Every kind of block and a database are drawn without an error."""
        self.assertEqual(self.run_script("demo_data.py", self.file).returncode, 0)
        self.start()
        for title in self.titles():
            self.press("Ctrl+K")
            self.type("".join(letter if letter.isascii() else " " for letter in title).split()[-1])
            self.press("Enter")
        self.close()


if __name__ == "__main__":
    unittest.main()
