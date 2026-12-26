"""Tests our own menu outside the screen by sending mouse and key events."""

import unittest

import wx

from ui.menu import LINE, SEPARATOR, Menu

app = wx.GetApp() or wx.App()


def labels(items):
    return [item[0].split("\t")[0] for item in items if item]


def choose(items, *path):
    """Finds a row by following the names, without opening the menu, and runs its action."""
    for name in path:
        items = next(item[1] for item in items if item and item[0].split("\t")[0] == name)
    items()


class MenuTest(unittest.TestCase):
    def setUp(self):
        self.picked = []
        self.frame = wx.Frame(None, pos=(-3000, 0))
        self.addCleanup(self.frame.Destroy)
        self.menu = Menu(
            self.frame,
            [
                ("Section", None),
                ("One\tCtrl+B", lambda: self.picked.append(1)),
                None,
                (
                    "Child",
                    [
                        ("Two", lambda: self.picked.append(2)),
                        ("Three", lambda: self.picked.append(3)),
                    ],
                ),
            ],
            search=True,
        )
        self.menu.open(wx.Point(0, 0), activate=False)
        self.addCleanup(self.menu.close)

    def press(self, menu, *keys):
        for key in keys:
            event = wx.KeyEvent(wx.wxEVT_CHAR_HOOK)
            event.SetKeyCode(key)
            menu.on_key(event)
        app.ProcessPendingEvents()

    def mouse(self, menu, kind, y):
        event = wx.MouseEvent(kind)
        event.SetPosition(wx.Point(30, y))
        menu.list.GetEventHandler().ProcessEvent(event)
        app.ProcessPendingEvents()

    def test_keys_skip_lines(self):
        self.press(self.menu, wx.WXK_DOWN)
        self.assertEqual(self.menu.list.GetSelection(), 1)
        self.press(self.menu, wx.WXK_DOWN)
        self.assertEqual(self.menu.list.GetSelection(), 3)
        self.press(self.menu, wx.WXK_DOWN, wx.WXK_RETURN)
        self.assertEqual(self.picked, [1])

    def test_submenu(self):
        self.press(self.menu, wx.WXK_UP, wx.WXK_RIGHT)
        submenu = self.menu.submenu
        self.press(submenu, wx.WXK_LEFT)  # only the submenu closes
        self.assertIsNone(self.menu.submenu)
        self.assertFalse(self.menu.closed)
        self.press(self.menu, wx.WXK_RETURN)
        self.press(self.menu.submenu, wx.WXK_DOWN, wx.WXK_RETURN)
        self.assertEqual(self.picked, [3])
        self.assertTrue(self.menu.closed)

    def test_mouse(self):
        self.mouse(self.menu, wx.wxEVT_LEFT_UP, 5)  # a section heading cannot be selected
        self.assertFalse(self.menu.closed)
        self.mouse(self.menu, wx.wxEVT_MOTION, 2 * LINE + SEPARATOR + 5)
        self.assertTrue(self.menu.submenu.IsShown())
        self.mouse(self.menu, wx.wxEVT_MOTION, LINE + 5)
        self.assertIsNone(self.menu.submenu)
        self.mouse(self.menu, wx.wxEVT_LEFT_UP, LINE + 5)
        self.assertEqual(self.picked, [1])

    def test_search(self):
        self.menu.box.SetValue("THREE")
        self.assertEqual(labels(self.menu.list.items), ["Three"])
        self.press(self.menu, wx.WXK_RETURN)
        self.assertEqual(self.picked, [3])

    def test_search_without_result(self):
        self.menu.box.SetValue("missing")
        self.press(self.menu, wx.WXK_RETURN)
        self.assertEqual((labels(self.menu.list.items), self.picked), (["No results"], []))
        self.menu.box.SetValue("")
        self.assertEqual(len(self.menu.list.items), 4)


if __name__ == "__main__":
    unittest.main()
