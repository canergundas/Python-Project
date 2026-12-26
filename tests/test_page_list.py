"""Tests the page list in a real window outside the screen by sending mouse and key events."""

import unittest

import wx

from ui.page_list import BUTTON, FAVORITES, PRIVATE, PageList
from ui.theme import GAP, ROW_HEIGHT

app = wx.GetApp() or wx.App()

# Alpha (1) > Beta (2) > Gamma (3); Delta (4); Epsilon (5)
PAGES = [
    (1, None, "Alpha", None),
    (2, 1, "Beta", None),
    (3, 2, "Gamma", None),
    (4, None, "Delta", None),
    (5, None, "Epsilon", None),
]


class Actions:
    """Takes the place of the sidebar: writes down the calls in order."""

    def __init__(self):
        self.calls = []

    def __getattr__(self, name):
        return lambda *values, **named: self.calls.append((name, *values, *named.values()))


class PageListTest(unittest.TestCase):
    def setUp(self):
        self.actions = Actions()
        self.frame = wx.Frame(None, size=(260, 500), pos=(-3000, 0))
        self.addCleanup(self.frame.Destroy)
        self.list = PageList(self.frame, self.actions)
        self.list.show_pages(PAGES, [], {4}, {})
        self.frame.ShowWithoutActivating()
        wx.Yield()

    def titles(self):
        return [row.title for row in self.list.rows]

    def open(self, *ids):
        self.list.open |= {(PRIVATE, page_id) for page_id in ids}
        self.list.build()

    def mouse(self, kind, n, x=80, y=ROW_HEIGHT // 2):
        event = wx.MouseEvent(kind)
        event.SetPosition(wx.Point(x, n * ROW_HEIGHT + y))
        event.SetLeftDown(kind == wx.wxEVT_MOTION)
        self.list.GetEventHandler().ProcessEvent(event)

    def click(self, n, x=80):
        self.mouse(wx.wxEVT_LEFT_DOWN, n, x)
        self.mouse(wx.wxEVT_LEFT_UP, n, x)

    def drag(self, start, end, y=ROW_HEIGHT // 2):
        self.mouse(wx.wxEVT_LEFT_DOWN, start)
        self.mouse(wx.wxEVT_MOTION, end, y=y)
        self.mouse(wx.wxEVT_LEFT_UP, end, y=y)

    def press(self, key):
        event = wx.KeyEvent(wx.wxEVT_KEY_DOWN)
        event.SetKeyCode(key)
        self.list.GetEventHandler().ProcessEvent(event)

    def test_rows(self):
        self.assertEqual(self.titles(), [PRIVATE, "Alpha", "Delta", "Epsilon"])
        self.open(1, 2)
        self.assertEqual(self.titles(), [PRIVATE, "Alpha", "Beta", "Gamma", "Delta", "Epsilon"])
        self.assertEqual([row.depth for row in self.list.rows], [0, 0, 1, 2, 0, 0])
        self.assertEqual(
            [row.icon for row in self.list.rows if row.id in (1, 4)], ["page", "database"]
        )

    def test_favorites(self):
        self.list.show_pages(PAGES, [(3, "Gamma")], set(), {})
        self.assertEqual(self.titles(), [FAVORITES, "Gamma", PRIVATE, "Alpha", "Delta", "Epsilon"])

    def test_refresh_keeps_open_branches_and_selection(self):
        self.open(1)
        self.list.SetSelection(2)
        self.list.show_pages([(6, None, "New", None)] + PAGES, [], set(), {})
        self.assertEqual(self.titles(), [PRIVATE, "New", "Alpha", "Beta", "Delta", "Epsilon"])
        self.assertEqual(self.list.rows[self.list.GetSelection()].title, "Beta")

    def test_current_opens_branch(self):
        self.list.show_current(3)
        self.assertIn("Gamma", self.titles())
        self.assertEqual(self.list.path(3), [1, 2, 3])

    def test_click(self):
        arrow, width = self.list.arrow_x(self.list.rows[1]) + 5, self.list.GetClientSize().width
        self.click(1)
        self.click(1, width - GAP - 5)
        self.click(1, width - GAP - BUTTON - 5)
        self.click(0, width - GAP - 5)
        self.assertEqual(
            self.actions.calls,
            [("open_page", 1), ("add_page", 1), ("page_menu", 1), ("add_page", None)],
        )
        self.list.open = {(PRIVATE, None)}
        self.list.build()
        self.click(1, arrow)
        self.assertIn("Beta", self.titles())
        self.click(1, arrow)
        self.assertNotIn("Beta", self.titles())
        self.click(3, arrow)
        self.assertIn("No pages inside", self.titles())
        self.click(0)
        self.assertEqual(self.titles(), [PRIVATE])

    def test_database_rows_are_hidden(self):
        self.list.show_pages(
            PAGES + [(6, 4, "Row", None), (7, 6, "Inside the row", None)], [], {4}, {}
        )
        self.open(4)
        self.assertNotIn("Row", self.titles())
        # No arrow
        self.assertEqual(self.list.part_at(2, self.list.arrow_x(self.list.rows[2])), "")
        self.list.show_current(7)
        self.assertEqual(self.list.rows[self.list.GetSelection()].id, 4)

    def test_drag(self):
        self.drag(3, 1)  # Epsilon into Alpha
        self.drag(3, 1, y=3)  # before Alpha
        self.assertEqual(self.actions.calls[0], ("move_page", 5, 1))
        self.assertEqual(self.actions.calls[1], ("move_page", 5, None, 1))
        self.drag(1, 10)  # into the space below the list
        self.assertEqual(self.actions.calls[2], ("move_page", 1, None))

    def test_drag_not_allowed(self):
        self.open(1, 2)
        self.drag(1, 1, y=ROW_HEIGHT - 1)  # itself
        self.drag(1, 3)  # its own subpage
        self.assertEqual([call for call in self.actions.calls if call[0] == "move_page"], [])
        self.assertFalse(self.list.HasCapture())

    def test_escape_cancels_drag(self):
        self.mouse(wx.wxEVT_LEFT_DOWN, 3)
        self.mouse(wx.wxEVT_MOTION, 1)
        self.press(wx.WXK_ESCAPE)
        self.mouse(wx.wxEVT_LEFT_UP, 1)
        self.assertEqual(self.actions.calls, [])

    def test_keys(self):
        self.list.SetSelection(1)
        self.press(wx.WXK_RIGHT)
        self.assertIn("Beta", self.titles())
        self.list.SetSelection(2)
        self.press(wx.WXK_RETURN)
        self.press(wx.WXK_DELETE)
        self.assertEqual(self.actions.calls, [("open_page", 2), ("delete_page", 2, True)])
        self.press(wx.WXK_LEFT)  # on a closed page, goes to the parent
        self.assertEqual(self.list.GetSelection(), 1)
        self.press(wx.WXK_LEFT)
        self.assertNotIn("Beta", self.titles())

    def test_edit_title(self):
        for save, calls in ((False, []), (True, [("rename_page", 1, "New name")])):
            self.list.SetSelection(1)
            self.press(wx.WXK_F2)
            self.assertEqual(self.list.title_box.GetValue(), "Alpha")
            self.list.title_box.ChangeValue("New name ")
            self.list.end_edit(1, save)
            self.assertIsNone(self.list.title_box)
            self.assertEqual(self.actions.calls, calls)


if __name__ == "__main__":
    unittest.main()
