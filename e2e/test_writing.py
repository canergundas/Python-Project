"""Writing on a page with the keyboard."""

import unittest

from desktop import DesktopCase


class WritingTest(DesktopCase):
    def setUp(self):
        super().setUp()
        self.start()

    def check(self, title, *blocks):
        self.wait_for(lambda: self.blocks(title), list(blocks))

    def test_first_page(self):
        self.add_page("Shopping", "Buy these today")
        self.check("Shopping", ("text", "Buy these today"))
        self.close()

    def test_block_types_while_typing(self):
        self.add_page("Trip", "# Plan", "- tent", "map", "", "1. drive", "", "[] book a room")
        self.check(
            "Trip",
            ("h1", "Plan"),
            ("bullet", "tent"),
            ("bullet", "map"),
            ("number", "drive"),
            ("todo", "book a room"),
        )
        self.close()

    def test_slash_menu(self):
        self.add_page("Tasks", "/todo")
        self.press("Enter")
        self.type("call the bank")
        self.press("Enter")
        self.press("Enter")  # an empty to-do becomes text again
        self.type("/table")
        self.press("Enter")
        self.type("name")
        self.press("Tab")
        self.type("price")
        self.wait_for(lambda: [kind for kind, _ in self.blocks("Tasks")][:2], ["todo", "table"])
        self.wait_for(
            lambda: self.blocks("Tasks")[1][1].split("\n")[0].split("\t")[:2], ["name", "price"]
        )
        self.close()

    def test_check_and_indent(self):
        self.add_page("Tasks", "[] first", "second")
        self.press("Tab")
        self.press("Ctrl+Enter")
        self.wait_for(
            lambda: self.query(
                "SELECT text, checked, json_extract(extra, '$.indent') FROM block ORDER BY pos"
            ),
            [("first", 0, 0), ("second", 1, 1)],
        )
        self.close()

    def test_undo_and_redo(self):
        self.add_page("Draft", "one", "two")
        self.check("Draft", ("text", "one"), ("text", "two"))
        self.press("Ctrl+Shift+1")
        self.check("Draft", ("text", "one"), ("h1", "two"))
        self.press("Ctrl+Z")
        self.check("Draft", ("text", "one"), ("text", "two"))
        self.press("Ctrl+Shift+Z")
        self.check("Draft", ("text", "one"), ("h1", "two"))
        self.close()

    def test_split_and_merge(self):
        self.add_page("Draft", "onetwo")
        self.press("Left", 3)
        self.press("Enter")
        self.check("Draft", ("text", "one"), ("text", "two"))
        self.press("Backspace")
        self.check("Draft", ("text", "onetwo"))
        self.close()

    def test_move_duplicate_and_delete_blocks(self):
        self.add_page("Order", "a", "b", "c")
        self.press("Alt+Up")
        self.check("Order", ("text", "a"), ("text", "c"), ("text", "b"))
        self.press("Ctrl+D")
        self.check("Order", ("text", "a"), ("text", "c"), ("text", "c"), ("text", "b"))
        self.press("Escape")  # selects the whole block
        self.press("Shift+Up")
        self.press("Delete")
        self.check("Order", ("text", "a"), ("text", "b"))
        self.close()

    def test_copy_and_paste_blocks(self):
        self.add_page("Copy", "# head", "body")
        self.press("Escape")
        self.press("Shift+Up")
        self.press("Ctrl+C")
        self.press("Down")
        self.press("Ctrl+V")
        self.check("Copy", ("h1", "head"), ("text", "body"), ("h1", "head"), ("text", "body"))
        self.close()

    def test_link_to_page(self):
        self.add_page("Target")
        self.add_page("Source", "[[Targ")
        self.press("Enter")
        target = self.query("SELECT id FROM page WHERE title = 'Target'")[0][0]
        self.wait_for(
            lambda: self.query(
                "SELECT json_extract(extra, '$.page') FROM block WHERE type = 'page'"
            ),
            [(target,)],
        )
        self.close()


if __name__ == "__main__":
    unittest.main()
