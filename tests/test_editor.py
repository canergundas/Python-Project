"""Editörü ekran dışındaki gerçek bir pencerede, tuş olayları göndererek sınar."""
import unittest

import wx

from core.document import Block, Document
from ui.editor import Editor
from ui.theme import DARK

app = wx.App()


class EditorTest(unittest.TestCase):
    def open(self, *blocks):
        self.changes = 0
        self.frame = wx.Frame(None, size=(700, 600), pos=(-3000, 0))
        self.editor = Editor(self.frame, self.count_change)
        self.editor.show(Document([Block(*block) for block in blocks]))
        self.frame.ShowWithoutActivating()
        self.editor.fit_all()
        self.addCleanup(self.frame.Destroy)

    def count_change(self):
        self.changes += 1

    def press(self, i, key, cursor=None, ctrl=False, alt=False):
        box = self.editor.rows[i].box
        if cursor is not None:
            box.set_cursor(cursor)
        event = wx.KeyEvent(wx.wxEVT_KEY_DOWN)
        event.SetEventObject(box)
        event.SetKeyCode(key)
        event.SetControlDown(ctrl)
        event.SetAltDown(alt)
        box.GetEventHandler().ProcessEvent(event)

    def type(self, i, text):
        for letter in text:
            self.editor.rows[i].box.WriteText(letter)

    def check(self, *expected):
        """Hem Document hem ekran beklenen (tür, yazı) listesini göstermeli."""
        self.assertEqual([(b.type, b.text) for b in self.editor.document.blocks], list(expected))
        self.assertEqual([(r.shown[0], r.box.GetValue()) for r in self.editor.rows], list(expected))

    def markers(self):
        return [row.marker.GetLabel() for row in self.editor.rows]

    def test_enter_and_backspace(self):
        self.open(("text", "merhaba"))
        self.press(0, wx.WXK_RETURN, cursor=3)
        self.check(("text", "mer"), ("text", "haba"))
        self.press(1, wx.WXK_BACK, cursor=0)
        self.check(("text", "merhaba"))
        self.assertEqual(self.editor.rows[0].box.get_selected_range(), (3, 3))
        self.press(0, wx.WXK_BACK, cursor=0)
        self.check(("text", "merhaba"))
        self.assertEqual(self.changes, 2)

    def test_enter_with_selection_and_emoji(self):
        self.open(("text", "😀merhaba"))
        self.press(0, wx.WXK_RETURN, cursor=4)
        self.check(("text", "😀mer"), ("text", "haba"))
        self.editor.rows[1].box.SetSelection(1, 3)
        self.press(1, wx.WXK_RETURN)
        self.check(("text", "😀mer"), ("text", "h"), ("text", "a"))

    def test_delete_joins_next(self):
        self.open(("text", "a"), ("text", "b"))
        self.press(0, wx.WXK_DELETE, cursor=1)
        self.check(("text", "ab"))

    def test_typing_and_shortcuts(self):
        for typed, type in (("# ", "h1"), ("## ", "h2"), ("- ", "bullet"), ("1. ", "number"), ("[] ", "todo"), ("> ", "quote")):
            self.open(("text", ""))
            self.type(0, typed + "ığüşöçİ")
            self.check((type, "ığüşöçİ"))
        self.open(("text", ""))
        self.type(0, "#etiket 1/2")
        self.check(("text", "#etiket 1/2"))
        self.assertFalse(self.editor.menu.IsShown())

    def test_undone_shortcut_stays_text(self):
        self.open(("text", ""))
        self.type(0, "- ")
        self.editor.undo()
        self.type(0, "x")
        self.check(("text", "- x"))

    def test_slash_menu(self):
        self.open(("text", ""))
        self.type(0, "/baş")
        self.assertTrue(self.editor.menu.IsShown())
        self.press(0, wx.WXK_DOWN)
        self.press(0, wx.WXK_RETURN)
        self.check(("h2", ""))
        self.assertFalse(self.editor.menu.IsShown())

        self.open(("text", ""))
        self.type(0, "/")
        self.press(0, wx.WXK_ESCAPE)
        self.assertFalse(self.editor.menu.IsShown())
        self.check(("text", "/"))

        self.open(("text", ""))
        self.type(0, "/yok")
        self.assertFalse(self.editor.menu.IsShown())

    def test_slash_menu_click(self):
        self.open(("text", ""))
        self.type(0, "/")
        menu_list = self.editor.menu.list
        third = next(y for y in range(200) if menu_list.HitTest(wx.Point(20, y)) == 2)
        click = wx.MouseEvent(wx.wxEVT_LEFT_DOWN)
        click.SetPosition(wx.Point(20, third + 2))
        menu_list.GetEventHandler().ProcessEvent(click)
        self.check(("h2", ""))
        self.assertFalse(self.editor.menu.IsShown())

    def test_type_change_keeps_text(self):
        self.open(("text", "yazı"))
        for type in ("h1", "h2", "bullet", "number", "todo", "quote", "code", "text"):
            self.editor.document.set_type(0, type)
            self.editor.sync()
            self.check((type, "yazı"))

    def test_code_block(self):
        self.open(("code", "ab"))
        self.press(0, wx.WXK_RETURN, cursor=1)
        self.check(("code", "a\nb"))
        self.assertEqual(self.editor.rows[0].box.get_selected_range(), (2, 2))
        self.press(0, wx.WXK_RETURN, ctrl=True)
        self.check(("code", "a\nb"), ("text", ""))

    def test_markers(self):
        self.open(("number", "a"), ("number", "b"), ("text", ""), ("number", "c"), ("todo", "d"), ("bullet", "e"))
        self.assertEqual(self.markers(), ["1.", "2.", "", "1.", "☐", "•"])
        self.press(0, wx.WXK_RETURN, cursor=1)
        self.assertEqual(self.markers()[:3], ["1.", "2.", "3."])
        click = wx.MouseEvent(wx.wxEVT_LEFT_DOWN)
        click.SetEventObject(self.editor.rows[5].marker)
        self.editor.rows[5].marker.GetEventHandler().ProcessEvent(click)
        self.assertEqual(self.markers()[5], "☑")
        self.assertTrue(self.editor.document.blocks[5].checked)

    def test_move_and_undo(self):
        self.open(("text", "a"), ("h1", "b"), ("text", "c"))
        self.press(0, wx.WXK_UP, alt=True)
        self.press(2, wx.WXK_DOWN, alt=True)
        self.check(("text", "a"), ("h1", "b"), ("text", "c"))
        self.press(0, wx.WXK_DOWN, alt=True)
        self.check(("h1", "b"), ("text", "a"), ("text", "c"))
        self.press(1, ord("Z"), ctrl=True)
        self.check(("text", "a"), ("h1", "b"), ("text", "c"))
        self.press(1, ord("Y"), ctrl=True)
        self.check(("h1", "b"), ("text", "a"), ("text", "c"))

    def test_undo_mixed_steps(self):
        self.open(("text", ""))
        self.type(0, "abcd")
        self.press(0, wx.WXK_RETURN, cursor=2)
        self.editor.document.set_type(1, "h1")
        self.editor.sync()
        self.press(1, wx.WXK_UP, alt=True)
        self.check(("h1", "cd"), ("text", "ab"))
        for expected in ([("text", "ab"), ("h1", "cd")], [("text", "ab"), ("text", "cd")], [("text", "abcd")], [("text", "")]):
            self.editor.undo()
            self.check(*expected)
        self.editor.undo()
        for _ in range(4):
            self.editor.redo()
        self.check(("h1", "cd"), ("text", "ab"))

    def drag(self, i, y):
        for kind, target, height in ((wx.wxEVT_LEFT_DOWN, self.editor.rows[i].handle, 0),
                                     (wx.wxEVT_MOTION, self.editor, y), (wx.wxEVT_LEFT_UP, self.editor, y)):
            event = wx.MouseEvent(kind)
            event.SetEventObject(target)
            event.SetPosition(wx.Point(10, height))
            target.GetEventHandler().ProcessEvent(event)

    def test_drag(self):
        self.open(("text", "a"), ("text", "b"), ("text", "c"))
        middle = self.editor.rows[1].GetRect()
        self.drag(0, middle.GetBottom())
        self.check(("text", "b"), ("text", "a"), ("text", "c"))
        self.drag(0, 5000)
        self.check(("text", "a"), ("text", "c"), ("text", "b"))
        self.drag(2, -5000)
        self.check(("text", "b"), ("text", "a"), ("text", "c"))
        self.drag(1, self.editor.rows[1].GetRect().y + 5)
        self.check(("text", "b"), ("text", "a"), ("text", "c"))
        self.assertFalse(self.editor.HasCapture())
        self.assertFalse(self.editor.drop_line.IsShown())

    def test_box_grows(self):
        self.open(("text", "uzun kelime " * 60), ("text", "alt"))
        rows = self.editor.rows
        wide = rows[0].GetSize().height
        self.assertGreaterEqual(rows[1].GetPosition().y, rows[0].GetRect().GetBottom())
        self.frame.SetSize((400, 600))
        self.editor.fit_all()
        self.assertGreater(rows[0].GetSize().height, wide)
        self.assertGreaterEqual(rows[1].GetPosition().y, rows[0].GetRect().GetBottom())

    def test_page_and_theme_change(self):
        self.open(("text", "a"), ("todo", "b", True), ("code", "c"))
        self.editor.set_theme(DARK)
        self.assertEqual(self.editor.rows[0].box.GetBackgroundColour(), wx.Colour(DARK["back"]))
        self.editor.show(Document([Block("h1", "yeni")]))
        self.check(("h1", "yeni"))
        self.editor.show(Document())
        self.check(("text", ""))
        self.assertEqual(self.changes, 0)


if __name__ == "__main__":
    unittest.main()
