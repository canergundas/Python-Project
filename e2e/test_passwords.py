"""Page passwords: locking a page, a wrong and a right password, and locking after a restart."""

import unittest

from desktop import TITLE_BAR, DesktopCase


class PasswordsTest(DesktopCase):
    def click_lock(self):
        """Clicks the lock button at the right of the top bar."""
        self.click(self.window.right - 92, self.window.top + TITLE_BAR + 22)

    def click_first_line(self):
        """Clicks to the right of the text, which puts the cursor at the end of the line."""
        self.click((self.window.left + self.window.right) // 2, self.window.top + TITLE_BAR + 184)

    def lock_page(self, password):
        self.click_lock()
        for _ in range(2):  # the password and its confirmation
            self.type(password)
            self.press("Enter")
        self.wait_for(lambda: self.query("SELECT count(*) FROM page_password"), [(1,)])

    def enter_password(self, password):
        self.type(password)
        self.press("Enter")

    def test_password_opens_page_after_restart(self):
        self.start()
        self.add_page("Diary", "Monday")
        self.lock_page("secret")
        self.restart()  # the program forgets which pages were unlocked
        self.enter_password("wrong")
        self.press("Ctrl+Shift+1")  # would turn the line into a heading if the page were open
        self.press("Ctrl+A")
        self.enter_password("secret")
        self.click_first_line()
        self.type(" evening")
        self.wait_for(lambda: self.blocks("Diary"), [("text", "Monday evening")])
        self.close()

    def test_search_hides_text_of_locked_page(self):
        self.start()
        self.add_page("Diary", "Monday")
        self.lock_page("secret")
        self.add_page("Work")
        self.press("Ctrl+K")
        self.type("monday")
        self.press("Enter")  # nothing to open
        self.press("Escape")
        self.assertEqual(self.open_page(), "Work")
        self.close()


if __name__ == "__main__":
    unittest.main()
