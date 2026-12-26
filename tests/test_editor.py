"""Tests the editor in a real window outside the screen by sending key and mouse events."""

import io
import random
import unittest
from unittest.mock import patch

import wx

from core.document import SHORTCUTS, Block, Document
from core.page_look import Look
from core.styles import ALL, BOLD, CODE, DIGITS, ITALIC, STRIKE, UNDERLINE, fill
from core.table import cells
from tests.test_menu import choose, labels
from ui.editor import TYPE_KEYS, Editor
from ui.slash_menu import ITEMS, TYPES
from ui.theme import COLOR_NAMES, DARK, HANDLES_WIDTH, LIGHT, PAGE_WIDTH, face

app = wx.GetApp() or wx.App()
ENTER, BACK, DELETE, ESC, TAB, UP, DOWN = (
    wx.WXK_RETURN,
    wx.WXK_BACK,
    wx.WXK_DELETE,
    wx.WXK_ESCAPE,
    wx.WXK_TAB,
    wx.WXK_UP,
    wx.WXK_DOWN,
)


class EditorCase(unittest.TestCase):
    def setUp(self):
        self.clipboard = ""  # tests do not touch the user's real clipboard
        for name, fake in (
            ("read_clipboard", lambda: self.clipboard),
            ("write_clipboard", self.set_clipboard),
            ("read_clipboard_picture", lambda: None),
            ("pick_image", lambda parent, images: None),
            ("show_menu", lambda *values, **named: None),
        ):
            patcher = patch("ui.editor." + name, fake)
            patcher.start()
            self.addCleanup(patcher.stop)

    def set_clipboard(self, text):
        self.clipboard = text

    def on_box_copy(self, event):
        self.clipboard = event.GetEventObject().GetStringSelection() or self.clipboard

    pages = None

    def open(self, *blocks):
        """Blocks are given as (type, text, checked, indent) or as a Block."""
        self.changes = 0
        self.frame = wx.Frame(None, size=(700, 600), pos=(-3000, 0))
        self.editor = Editor(self.frame, self.count_change, self.pages)
        self.editor.show(Document([b if isinstance(b, Block) else Block(*b) for b in blocks]))
        # The box's own copying must not reach the real clipboard either
        for kind in (wx.EVT_TEXT_COPY, wx.EVT_TEXT_CUT):
            self.frame.Bind(kind, self.on_box_copy)
        self.frame.ShowWithoutActivating()
        self.editor.fit_all()
        self.addCleanup(self.frame.Destroy)

    def count_change(self):
        self.changes += 1

    # --- Acting like a user ---

    def press(self, key, i=None, cursor=None, ctrl=False, shift=False, alt=False):
        """Without i the key goes to the editor itself, for the selected blocks."""
        target = self.editor if i is None else self.editor.rows[i].box
        if cursor is not None:
            target.set_cursor(cursor)
        event = wx.KeyEvent(wx.wxEVT_KEY_DOWN)
        event.SetEventObject(target)
        event.SetKeyCode(ord(key) if isinstance(key, str) else key)
        event.SetControlDown(ctrl)
        event.SetShiftDown(shift)
        event.SetAltDown(alt)
        target.GetEventHandler().ProcessEvent(event)

    def type(self, i, text):
        for letter in text:
            self.editor.rows[i].box.WriteText(letter)

    def mouse(self, kind, target, x=10, y=0, shift=False):
        event = wx.MouseEvent(kind)
        event.SetEventObject(target)
        event.SetPosition(wx.Point(x, y))
        event.SetShiftDown(shift)
        target.GetEventHandler().ProcessEvent(event)

    def drag(self, i, y):
        self.mouse(wx.wxEVT_LEFT_DOWN, self.editor.rows[i].handle)
        self.mouse(wx.wxEVT_MOTION, self.editor, y=y)
        self.mouse(wx.wxEVT_LEFT_UP, self.editor, y=y)

    # --- Checks ---

    def check(self, *expected):
        self.assertEqual([(b.type, b.text) for b in self.editor.document.blocks], list(expected))
        self.check_screen()

    def check_shape(self, expected):
        blocks = self.editor.document.blocks
        self.assertEqual("|".join("  " * b.indent + b.text for b in blocks), expected)
        self.check_screen()

    def check_screen(self):
        """The screen must match the document exactly."""
        editor, document = self.editor, self.editor.document
        self.assertEqual([row.shown for row in editor.rows], document.blocks)
        self.assertEqual(
            [row.box.GetValue() for row in editor.rows], [b.text for b in document.blocks]
        )
        self.assertEqual([row.IsShown() for row in editor.rows], document.visible())
        self.assertEqual(editor.page.GetItemCount(), len(document.blocks))
        chosen = range(0)
        if editor.selected:
            chosen = range(editor.selected[0], document.range_end(*editor.selected))
        self.assertEqual([i for i, row in enumerate(editor.rows) if row.look[-1]], list(chosen))
        for row, block in zip(editor.rows, document.blocks):
            # The text of the cells is in separate boxes, its own box is hidden
            if block.type != "table":
                self.check_styles(row, block)
            self.assertEqual(bool(row.content), block.type in ("image", "table"))
            if block.type == "table":
                self.assertEqual(
                    [[box.GetValue() for box in line] for line in row.content.cells],
                    cells(block.text),
                )
        bottom = None
        for i, row in enumerate(editor.rows):
            block = document.blocks[i]
            markers = {
                "bullet": "•",
                "number": f"{document.number(i)}.",
                "todo": "☑" if block.checked else "☐",
                "toggle": "▾" if block.open else "▸",
                "callout": "💡",
                "page": "📚" if block.page == 2 else "▯",
            }
            self.assertEqual(row.marker.GetLabel(), markers.get(block.type, ""))
            if row.IsShown():
                if bottom is not None:
                    self.assertGreater(row.GetPosition().y, bottom)
                bottom = row.GetRect().GetBottom()

    def check_styles(self, row, block):
        """Each letter must have the same style on the screen as in the document."""
        base = row.box.GetFont()
        selection = row.box.GetSelection()
        # GetStyle gives a wrong result for the letter next to the cursor
        row.box.SetInsertionPoint(0)
        for i, digit in enumerate(fill(block.text, block.styles)):
            if block.text[i] == "\n" or (not block.styles and i > 3):
                continue
            attr = wx.TextAttr()
            row.box.GetStyle(row.box.to_position(i), attr)
            font, value = attr.GetFont(), DIGITS.index(digit) % ALL
            self.assertEqual(
                (
                    font.GetWeight() >= 700,
                    font.GetStyle() == wx.FONTSTYLE_ITALIC,
                    font.GetStrikethrough(),
                    font.GetFaceName() == "Consolas" or block.text[i] == "😀",
                    font.GetPointSize(),
                ),
                (
                    bool(value & BOLD) or base.GetWeight() >= 700,
                    bool(value & ITALIC),
                    bool(value & STRIKE) or base.GetStrikethrough(),
                    bool(value & CODE) or block.type == "code" or block.text[i] == "😀",
                    base.GetPointSize(),
                ),
                (block, i),
            )
            if "http" not in block.text:
                self.assertEqual(font.GetUnderlined(), bool(value & UNDERLINE), (block, i))
        row.box.SetSelection(*selection)


class TextStyleTest(EditorCase):
    def test_keys(self):
        for key, shift, style in (
            ("B", 0, BOLD),
            ("I", 0, ITALIC),
            ("U", 0, UNDERLINE),
            ("E", 0, CODE),
            ("S", 1, STRIKE),
        ):
            self.open(("text", "😀abc"))
            for expected in ("0" + DIGITS[style] * 2 + "0", ""):
                # An emoji is two characters on Windows
                self.editor.rows[0].box.SetSelection(2, 4)
                self.press(key, 0, ctrl=True, shift=bool(shift))
                self.assertEqual(self.editor.document.blocks[0].styles, expected)
                self.assertEqual(self.editor.rows[0].box.GetSelection(), (2, 4))
                self.check_screen()
            self.editor.undo()
            self.check_screen()

    def test_type_with_style(self):
        self.open(("text", "a"))
        self.editor.rows[0].box.set_cursor(1)
        self.press("B", 0, ctrl=True)
        self.press("I", 0, ctrl=True)
        self.type(0, "bc")
        self.press("B", 0, ctrl=True)
        self.press("I", 0, ctrl=True)
        self.type(0, "d")
        self.assertEqual(self.editor.document.blocks[0].styles, "0330")
        self.check(("text", "abcd"))

    def test_marks(self):
        for typed, text, styles in (
            ("**ab** c", "ab c", "1100"),
            ("x *i* y", "x i y", "00200"),
            ("`k`", "k", "g"),
            ("~s~", "s", "8"),
            ("~~s~~!", "s!", None),
            ("2 * 3 * 4", "2 * 3 * 4", ""),
        ):
            self.open(("text", ""))
            self.type(0, typed)
            if styles is not None:
                self.assertEqual(
                    (self.editor.document.blocks[0].text, self.editor.document.blocks[0].styles),
                    (text, styles),
                )
            self.check_screen()

    def test_selected_blocks(self):
        self.open(("text", "a"), ("divider", ""), ("code", "c"), ("h1", "d"))
        self.editor.select(0, 3)
        self.press("B", ctrl=True)
        self.assertEqual([b.styles for b in self.editor.document.blocks], ["1", "", "", "1"])
        self.assertEqual(self.editor.selected, (0, 3))
        self.check_screen()

    def test_look_changes_keep_styles(self):
        self.open(Block("text", "abcd", styles="1g28"), Block("todo", "x", styles="4"))
        for block_type in ("h1", "quote", "bullet", "text"):
            self.editor.document.set_type(0, block_type)
            self.editor.document.toggle(1)
            self.editor.sync()
            self.check_screen()
        self.editor.set_theme(DARK)
        self.check_screen()
        self.press("7", 0, ctrl=True, shift=True)
        self.press(ENTER, 0, cursor=2)
        self.check_screen()
        self.press("8", 0, ctrl=True, shift=True)
        self.check_screen()

    def test_copy_keeps_style(self):
        self.open(Block("text", "abc", styles="011"), Block())
        self.editor.rows[0].box.SetSelection(1, 3)
        self.press("C", 0, ctrl=True)
        self.assertEqual(self.clipboard, "bc")  # the text box itself copies the text
        self.press("V", 1, ctrl=True)
        self.assertEqual(self.editor.document.blocks[1], Block(text="bc", styles="11"))
        self.check_screen()

    def test_copy_without_selection_keeps_last_copy(self):
        self.open(Block("text", "abc", styles="111"), Block())
        self.editor.rows[0].box.SetSelection(0, 3)
        self.press(wx.WXK_INSERT, 0, ctrl=True)
        self.press("C", 1, ctrl=True)
        self.press(wx.WXK_INSERT, 1, shift=True)
        self.assertEqual(self.editor.document.blocks[1], Block(text="abc", styles="111"))

    def test_replace_styled_word(self):
        self.open(Block("text", "ab cd", styles="00011"))
        self.editor.rows[0].box.SetSelection(3, 5)
        self.type(0, "xy")
        self.assertEqual(self.editor.document.blocks[0], Block(text="ab xy", styles="00011"))
        self.check_screen()

    def test_children_get_style_and_color(self):
        self.open(("bullet", "main"), ("bullet", "sub", False, 1), ("text", "end"))
        self.editor.select(0, 0)
        self.press("B", ctrl=True)
        choose(self.editor.block_menu(0, 0), "Color", "Blue text")
        self.assertEqual(
            [(b.styles, b.color) for b in self.editor.document.blocks],
            [("1111", "blue"), ("111", "blue"), ("", "")],
        )

    def test_links(self):
        self.open(("text", "x https://python.org file:///c:/a.exe www.a.com"))
        opened = []
        with patch("wx.LaunchDefaultBrowser", opened.append):
            for start, end in ((2, 20), (21, 37), (38, 47)):
                for kind in (wx.wxEVT_LEFT_DOWN, wx.wxEVT_LEFT_UP):
                    box = self.editor.rows[0].box
                    event = wx.TextUrlEvent(box.GetId(), wx.MouseEvent(kind), start, end)
                    event.SetEventObject(box)
                    box.GetEventHandler().ProcessEvent(event)
        self.assertEqual(opened, ["https://python.org", "https://www.a.com"])


class WritingTest(EditorCase):
    def test_enter_and_backspace(self):
        self.open(("text", "welcome"))
        self.press(ENTER, 0, cursor=3)
        self.check(("text", "wel"), ("text", "come"))
        self.press(BACK, 1, cursor=0)
        self.check(("text", "welcome"))
        self.assertEqual(self.editor.rows[0].box.get_selected_range(), (3, 3))
        self.press(BACK, 0, cursor=0)
        self.check(("text", "welcome"))
        self.assertEqual(self.changes, 2)

    def test_enter_with_selection_and_emoji(self):
        self.open(("text", "😀welcome"))
        self.press(ENTER, 0, cursor=4)
        self.check(("text", "😀wel"), ("text", "come"))
        self.editor.rows[1].box.SetSelection(1, 3)
        self.press(ENTER, 1)
        self.check(("text", "😀wel"), ("text", "c"), ("text", "e"))

    def test_delete_joins_next(self):
        self.open(("text", "a"), ("text", "b"))
        self.press(DELETE, 0, cursor=1)
        self.check(("text", "ab"))
        self.press(DELETE, 0, cursor=2)
        self.check(("text", "ab"))

    def test_shortcuts(self):
        for typed, block_type in SHORTCUTS.items():
            with self.subTest(typed):
                self.open(("text", ""))
                self.type(0, typed)
                if block_type == "divider":
                    self.check(("divider", ""), ("text", ""))
                else:
                    self.type(0, "ığüşöçİ")
                    self.check((block_type, "ığüşöçİ"))

    def test_not_shortcuts(self):
        self.open(("text", ""))
        self.type(0, "#labels 1/2 - 3")
        self.check(("text", "#labels 1/2 - 3"))
        self.assertFalse(self.editor.menu.IsShown())

    def test_undone_shortcut_stays_text(self):
        self.open(("text", ""))
        self.type(0, "- ")
        self.editor.undo()
        self.type(0, "x")
        self.check(("text", "- x"))

    def test_deleting_does_not_trigger_shortcut(self):
        self.open(("text", "# x"))
        self.editor.rows[0].box.Remove(2, 3)
        self.check(("text", "# "))

    def test_code_block(self):
        self.open(("code", "ab"))
        self.press(ENTER, 0, cursor=1)
        self.check(("code", "a\nb"))
        self.assertEqual(self.editor.rows[0].box.get_selected_range(), (2, 2))
        self.press(TAB, 0)
        self.check(("code", "a\n    b"))
        self.press(TAB, 0, shift=True)
        self.check(("code", "a\n    b"))
        self.press(ENTER, 0, ctrl=True)
        self.check(("code", "a\n    b"), ("text", ""))

    def test_shift_enter(self):
        self.open(("text", "ab"))
        self.press(ENTER, 0, cursor=1, shift=True)
        self.check(("text", "a\nb"))

    def test_type_keys(self):
        self.open(("text", "text"))
        for key, block_type in TYPE_KEYS.items():
            self.press(key, 0, ctrl=True, shift=True)
            self.check((block_type, "text"))

    def test_altgr_letters_are_not_commands(self):
        self.open(("text", "a"), ("text", "b"))
        self.editor.rows[0].box.SetSelection(0, 1)
        for key in "QDZYE3":  # AltGr arrives as Ctrl+Alt
            self.press(key, 0, ctrl=True, alt=True)
            # If wx reports only Ctrl
            with patch("wx.GetKeyState", lambda state: state == wx.WXK_ALT):
                self.press(key, 0, ctrl=True)
        self.check(("text", "a"), ("text", "b"))
        self.assertEqual(self.editor.document.undo_steps, [])

    def test_arrows_between_blocks(self):
        self.open(("text", "abc"), ("divider", ""), ("text", "def"))
        self.editor.focus(0, 2)
        self.press(DOWN, 0)
        self.assertTrue(self.editor.rows[2].box.HasFocus())
        self.press(UP, 2)
        self.assertTrue(self.editor.rows[0].box.HasFocus())
        self.press(UP, 0)
        self.assertTrue(self.editor.rows[0].box.HasFocus())


class NestingTest(EditorCase):
    def test_tab(self):
        self.open(("bullet", "a"), ("bullet", "b"), ("bullet", "c"))
        self.press(TAB, 0)
        self.press(TAB, 1)
        self.press(TAB, 2)
        self.press(TAB, 2)
        self.check_shape("a|  b|    c")
        self.assertGreater(
            self.editor.rows[2].box.GetPosition().x, self.editor.rows[1].box.GetPosition().x
        )
        self.press(TAB, 1, shift=True)
        self.check_shape("a|b|  c")

    def test_toggle(self):
        self.open(("toggle", "list"), ("text", "inside", False, 1), ("text", "sub"))
        self.press(ENTER, 0, ctrl=True)
        self.assertFalse(self.editor.rows[1].IsShown())
        self.check_screen()
        self.press(DOWN, 0)
        self.assertTrue(self.editor.rows[2].box.HasFocus())
        self.mouse(wx.wxEVT_LEFT_DOWN, self.editor.rows[0].marker)
        self.assertTrue(self.editor.rows[1].IsShown())
        self.check_screen()

    def test_undo_inside_closed_toggle(self):
        self.open(Block("toggle", "a"), Block("text", "b", indent=1))
        self.editor.document.set_text(1, "c")
        self.editor.document.toggle(0)
        self.editor.sync()
        self.editor.undo()
        self.editor.undo()
        self.editor.redo()
        self.editor.redo()
        self.check_screen()

    def test_markers(self):
        self.open(
            ("number", "a"),
            ("number", "x", False, 1),
            ("number", "b"),
            ("text", ""),
            ("number", "c"),
            ("todo", "d"),
        )
        self.assertEqual(
            [row.marker.GetLabel() for row in self.editor.rows], ["1.", "1.", "2.", "", "1.", "☐"]
        )
        self.press(ENTER, 0, cursor=1)
        self.check_screen()
        self.mouse(wx.wxEVT_LEFT_DOWN, self.editor.rows[6].marker)
        self.assertTrue(self.editor.document.blocks[6].checked)
        self.check_screen()


class SelectionTest(EditorCase):
    def test_select_with_keys(self):
        self.open(("text", "a"), ("text", "b"), ("text", "c"))
        self.press(ESC, 1)
        self.assertEqual(self.editor.selected, (1, 1))
        self.press(DOWN, shift=True)
        self.assertEqual(self.editor.selected, (1, 2))
        self.check_screen()
        self.press(UP, shift=True)
        self.press(UP, shift=True)
        self.assertEqual(self.editor.selected, (0, 1))
        self.press(DOWN)
        self.assertEqual(self.editor.selected, (1, 1))
        self.press(ENTER)
        self.assertIsNone(self.editor.selected)
        self.assertTrue(self.editor.rows[1].box.HasFocus())
        self.check_screen()

    def test_select_from_text(self):
        self.open(("text", "a"), ("text", "b"), ("text", "c"))
        self.press(DOWN, 0, shift=True)
        self.assertEqual(self.editor.selected, (0, 1))
        self.editor.focus(0, 0)
        self.mouse(wx.wxEVT_LEFT_DOWN, self.editor.rows[2].box, shift=True)
        self.assertEqual(self.editor.selected, (0, 2))
        self.editor.focus(1, 0)
        self.assertIsNone(self.editor.selected)
        self.press("A", 1, ctrl=True)
        self.assertEqual(self.editor.rows[1].box.get_selected_range(), (0, 1))
        self.assertIsNone(self.editor.selected)
        self.press("A", 1, ctrl=True)
        self.assertEqual(self.editor.selected, (0, 2))
        self.check_screen()

    def test_delete_and_undo(self):
        self.open(("text", "a"), ("text", "b"), ("text", "c", False, 1), ("text", "d"))
        self.press(ESC, 1)
        self.press(DELETE)
        self.check_shape("a|d")
        self.assertTrue(self.editor.rows[0].box.HasFocus())
        self.editor.undo()
        self.check_shape("a|b|  c|d")
        self.editor.select(0, 3)
        self.press(BACK)
        self.check(("text", ""))

    def test_commands_keep_selection(self):
        self.open(("text", "a"), ("text", "b"), ("text", "c"), ("text", "d"))
        self.editor.select(1, 2)
        self.press(TAB)
        self.check_shape("a|  b|  c|d")
        self.press(TAB, shift=True)
        self.press(UP, alt=True)
        self.check_shape("b|c|a|d")
        self.assertEqual(self.editor.selected, (0, 1))
        self.press(DOWN, ctrl=True, shift=True)
        self.check_shape("a|b|c|d")
        self.press("D", ctrl=True)
        self.check_shape("a|b|c|b|c|d")
        self.assertEqual(self.editor.selected, (3, 4))
        self.press("1", ctrl=True, shift=True)
        self.check(
            ("text", "a"), ("text", "b"), ("text", "c"), ("h1", "b"), ("h1", "c"), ("text", "d")
        )
        for _ in range(6):
            self.editor.undo()
        self.check_shape("a|b|c|d")
        self.assertFalse(self.editor.document.undo_steps)

    def test_selection_survives_focus_change(self):
        self.open(("text", "a"), ("text", "b"))
        self.editor.select(0, 1)
        self.editor.rows[0].box.SetFocus()  # what Windows does on returning with Alt+Tab
        wx.Yield()
        self.assertEqual(self.editor.selected, (0, 1))
        self.check_screen()
        self.mouse(wx.wxEVT_LEFT_DOWN, self.editor.rows[1].box)
        self.assertIsNone(self.editor.selected)
        self.check_screen()

    def test_click_on_divider_and_handles(self):
        self.open(("text", "a"), ("divider", ""), ("text", "b"))
        self.mouse(wx.wxEVT_LEFT_DOWN, self.editor.rows[1].line)
        self.assertEqual(self.editor.selected, (1, 1))
        self.editor.focus(0, 0)
        self.mouse(wx.wxEVT_LEFT_DOWN, self.editor.rows[1].handle, shift=True)
        self.assertEqual(self.editor.selected, (0, 1))
        self.mouse(wx.wxEVT_LEFT_DOWN, self.editor.rows[2].handle, shift=True)
        self.assertEqual(self.editor.selected, (0, 2))
        self.assertFalse(self.editor.HasCapture())
        self.check_screen()

    def test_divider_is_selected_not_focused(self):
        self.open(("text", "a"), ("divider", ""))
        self.editor.focus(1, 0)
        self.assertEqual(self.editor.selected, (1, 1))
        self.press(ENTER)
        self.press(BACK)
        self.check(("text", "a"))

    def test_block_menu(self):
        self.open(("text", "both words"), ("text", "b"))
        menu = self.editor.block_menu(0, 0)
        self.assertEqual(
            labels(menu), ["Turn into", "Color", "Duplicate", "Delete", "2 words, 10 characters"]
        )
        self.assertNotIn("Divider", labels(menu[0][1]))
        self.assertIn("✓", menu[0][1][0][0])  # the current type is marked
        for name, block_type in TYPES[:-1]:
            choose(self.editor.block_menu(0, 0), "Turn into", name)
            self.assertEqual(self.editor.document.blocks[0].type, block_type)
            self.check_screen()
        for name, color in COLOR_NAMES:
            choose(self.editor.block_menu(0, 1), "Color", name + " background")
            self.assertEqual({b.color for b in self.editor.document.blocks}, {color + "_back"})
            self.assertEqual(
                self.editor.rows[1].box.GetBackgroundColour(), wx.Colour(DARK["select"])
            )
        choose(self.editor.block_menu(0, 0), "Duplicate")
        self.assertEqual(len(self.editor.rows), 3)
        choose(self.editor.block_menu(0, 1), "Delete")
        self.check(("text", "b"))

    def test_handle_click_opens_menu(self):
        self.open(("text", "a"), ("text", "b"))
        opened = []
        with patch("ui.editor.show_menu", lambda window, items, **named: opened.append(items)):
            self.mouse(wx.wxEVT_LEFT_DOWN, self.editor.rows[1].handle)
            self.mouse(wx.wxEVT_LEFT_UP, self.editor, y=self.editor.rows[1].GetPosition().y)
        self.assertEqual(len(opened), 1)
        self.assertEqual(self.editor.selected, (1, 1))
        self.assertFalse(self.editor.HasCapture())


class MoveTest(EditorCase):
    def test_move_with_keys(self):
        self.open(("text", "a"), ("h1", "b"), ("text", "c"))
        self.press(UP, 0, alt=True)
        self.press(DOWN, 2, alt=True)
        self.check(("text", "a"), ("h1", "b"), ("text", "c"))
        self.press(DOWN, 0, alt=True)
        self.check(("h1", "b"), ("text", "a"), ("text", "c"))
        self.press("Z", 1, ctrl=True)
        self.check(("text", "a"), ("h1", "b"), ("text", "c"))
        self.press("Z", 1, ctrl=True, shift=True)
        self.check(("h1", "b"), ("text", "a"), ("text", "c"))

    def test_drag(self):
        self.open(("text", "a"), ("text", "b"), ("text", "c"))
        self.drag(0, self.editor.rows[1].GetRect().GetBottom())
        self.check(("text", "b"), ("text", "a"), ("text", "c"))
        self.drag(0, 5000)
        self.check(("text", "a"), ("text", "c"), ("text", "b"))
        self.drag(2, -5000)
        self.check(("text", "b"), ("text", "a"), ("text", "c"))
        self.drag(1, self.editor.rows[1].GetRect().y + 1)
        self.check(("text", "b"), ("text", "a"), ("text", "c"))
        self.assertFalse(self.editor.HasCapture())
        self.assertFalse(self.editor.drop_line.IsShown())

    def test_drag_selection(self):
        self.open(("text", "a"), ("text", "b"), ("text", "c"))
        self.editor.select(0, 1)
        self.drag(1, 5000)
        self.check(("text", "c"), ("text", "a"), ("text", "b"))
        self.assertEqual(self.editor.selected, (1, 2))

    def test_keys_while_dragging(self):
        self.open(("text", "a"), ("text", "b"))
        self.mouse(wx.wxEVT_LEFT_DOWN, self.editor.rows[1].handle)
        self.mouse(wx.wxEVT_MOTION, self.editor, y=-50)
        self.press(DELETE)
        self.check(("text", "a"), ("text", "b"))
        self.press(ESC)
        self.mouse(wx.wxEVT_LEFT_UP, self.editor, y=-50)
        self.check(("text", "a"), ("text", "b"))
        self.assertFalse(self.editor.HasCapture())
        self.mouse(wx.wxEVT_LEFT_DOWN, self.editor.rows[1].handle)
        self.editor.show(Document())
        self.assertFalse(self.editor.HasCapture())


class SlashMenuTest(EditorCase):
    def names(self):
        return [item[0] for item in self.editor.menu.found]

    def test_every_item(self):
        for name, kind, value in ITEMS:
            with self.subTest(name):
                self.open(("text", ""))
                self.type(0, "/")
                while self.names()[self.editor.menu.list.GetSelection()] != name:
                    self.press(DOWN, 0)
                self.press(ENTER, 0)
                if kind in ("outline", "insert"):  # test_outline, SimpleTableTest and ImageTest
                    continue
                block = self.editor.document.blocks[0]
                self.assertEqual((block.type, block.color)[kind == "color"], value)
                self.assertEqual(block.text, "")
                self.assertFalse(self.editor.menu.IsShown())
                self.check_screen()

    def test_filter(self):
        self.open(("text", ""))
        self.type(0, "/hea")
        self.assertEqual(self.names(), ["Heading 1", "Heading 2", "Heading 3"])
        self.press(UP, 0)
        self.press(ENTER, 0)
        self.check(("h3", ""))
        self.type(0, "/todo")
        self.assertEqual(self.names(), ["To do"])

    def test_end_of_text(self):
        self.open(("text", "then after"))
        self.editor.rows[0].box.set_cursor(5)
        self.type(0, "/cod")
        self.press(ENTER, 0)
        self.check(("code", "then after"))
        self.assertEqual(self.editor.rows[0].box.get_selected_range(), (5, 5))

    def test_cursor_moved_while_open(self):
        for cursor in (0, 1, 9):
            self.open(("text", "ab cd"))
            self.editor.rows[0].box.set_cursor(3)
            self.type(0, "/hea")
            self.editor.rows[0].box.set_cursor(cursor)
            self.press(ENTER, 0)
            self.check(("h1", "ab cd"))

    def test_divider_keeps_text(self):
        self.open(("text", "urgent "))
        self.editor.rows[0].box.set_cursor(7)
        self.type(0, "/divid")
        self.press(ENTER, 0)
        self.check(("text", "urgent "), ("divider", ""), ("text", ""))

    def test_close(self):
        self.open(("text", ""))
        self.type(0, "/")
        self.press(ESC, 0)
        self.assertFalse(self.editor.menu.IsShown())
        self.check(("text", "/"))
        self.type(0, "x")
        self.assertFalse(self.editor.menu.IsShown())
        for text in ("/nosuchxy", "/ ", "a/", "1/2"):
            self.open(("text", ""))
            self.type(0, text)
            self.assertFalse(self.editor.menu.IsShown(), text)
        self.open(("text", ""))
        self.type(0, "/")
        self.editor.rows[0].box.Remove(0, 1)
        self.assertFalse(self.editor.menu.IsShown())

    def test_click(self):
        self.open(("text", ""))
        self.type(0, "/")
        menu_list = self.editor.menu.list
        third = next(y for y in range(200) if menu_list.VirtualHitTest(y) == 2)
        self.mouse(wx.wxEVT_LEFT_DOWN, menu_list, 20, third + 2)
        self.check(("h2", ""))
        self.assertFalse(self.editor.menu.IsShown())
        self.type(0, "/")
        self.editor.menu.list.ScrollToRow(5)  # the visible row is chosen in a scrolled list too
        self.mouse(wx.wxEVT_LEFT_DOWN, self.editor.menu.list, 20, third + 2)
        self.check((TYPES[8][1], ""))


class FakePages:
    def __init__(self):
        self.look, self.images = Look(), None
        self.titles = {1: "İstanbul trip", 2: "Lessons", 3: ""}
        self.opened = []
        self.names = []

    def set_title(self, title):
        self.names.append(title)

    def page_titles(self):
        return dict(self.titles)

    def open_page(self, page_id):
        self.opened.append(page_id)

    def backlinks(self):
        return []

    def page_icons(self):
        return {2: "📚"}

    def set_look(self, look):
        self.look = look

    def property_row(self):
        return None

    def create_page(self, title):
        self.titles[max(self.titles) + 1] = title
        return max(self.titles)


class PageLinkTest(EditorCase):
    def setUp(self):
        super().setUp()
        self.pages = FakePages()

    def names(self):
        return [item[0] for item in self.editor.menu.found]

    def test_pick_page(self):
        self.open(("text", ""))
        self.type(0, "[[")
        self.assertEqual(
            self.names(), ["İstanbul trip", "Lessons", "Untitled", "New page: Untitled"]
        )
        self.type(0, "ist")
        self.assertEqual(self.names(), ["İstanbul trip", "New page: ist"])
        self.press(ENTER, 0)
        self.check(("page", "İstanbul trip"), ("text", ""))
        self.assertEqual(self.editor.document.blocks[0].page, 1)
        self.editor.undo()
        self.check(("text", ""))

    def test_link_after_text(self):
        self.open(("text", "see: "), ("text", "end"))
        self.editor.rows[0].box.set_cursor(5)
        self.type(0, "[[less")
        self.press(ENTER, 0)
        self.check(("text", "see: "), ("page", "Lessons"), ("text", ""), ("text", "end"))

    def test_new_page(self):
        self.open(("text", ""))
        self.type(0, "[[New topic")
        self.assertEqual(self.names(), ["New page: New topic"])
        self.press(ENTER, 0)
        self.check(("page", "New topic"), ("text", ""))
        self.type(1, "/new sub")
        self.press(ENTER, 1)
        self.check(("page", "New topic"), ("page", ""), ("text", ""))

    def test_link_command(self):
        self.open(("text", ""))
        self.type(0, "/link t")
        self.press(ENTER, 0)
        self.assertTrue(self.editor.menu.IsShown())
        self.assertEqual(len(self.names()), 4)
        self.press(DOWN, 0)
        self.press(ENTER, 0)
        self.check(("page", "Lessons"), ("text", ""))

    def test_open(self):
        self.open(Block("page", "", page=2), Block(text="a"))
        self.check(("page", "Lessons"), ("text", "a"))
        self.assertFalse(self.editor.rows[0].box.IsEditable())
        self.mouse(wx.wxEVT_LEFT_DOWN, self.editor.rows[0].box)
        self.editor.select(0, 0)
        self.press(ENTER)
        wx.Yield()
        self.assertEqual(self.pages.opened, [2, 2])
        self.pages.titles[2] = "Notes"
        self.editor.sync()
        self.check(("page", "Notes"), ("text", "a"))
        self.press(BACK, 1, cursor=0)
        self.check(("text", "a"))
        self.assertTrue(self.editor.rows[0].box.IsEditable())

    def test_no_pages(self):
        self.pages = None
        self.open(("text", ""), Block("page", "x", page=1))
        self.type(0, "[[")
        self.assertFalse(self.editor.menu.IsShown())
        self.mouse(wx.wxEVT_LEFT_DOWN, self.editor.rows[1].box)
        self.type(0, " /new sub")
        self.assertFalse(self.editor.menu.IsShown())

    def test_outline(self):
        self.open(("h1", "One"), ("toggle", "list"), ("h2", "Two", False, 1), ("text", ""))
        self.editor.document.toggle(1)
        self.editor.sync()
        self.type(3, "/conte")
        self.press(ENTER, 3)
        self.assertEqual(self.names(), ["One", "    Two"])
        self.press(DOWN, 3)
        self.press(ENTER, 3)
        self.assertTrue(self.editor.rows[2].box.HasFocus())
        self.check(("h1", "One"), ("toggle", "list"), ("h2", "Two"), ("text", ""))
        self.open(("text", ""))
        self.type(0, "/conte")
        self.press(ENTER, 0)
        self.assertFalse(self.editor.menu.IsShown())
        self.check(("text", ""))


class FormatBarTest(EditorCase):
    def select(self, i, start, end):
        row = self.editor.rows[i]
        row.box.SetFocus()
        row.box.SetSelection(start, end)
        # A window outside the screen may not be able to get the focus
        with patch.object(row.box, "HasFocus", lambda: True):
            self.editor.update_bar(row)

    def click(self, n):
        place = self.editor.bar.cell(n)
        self.mouse(wx.wxEVT_LEFT_DOWN, self.editor.bar, place.x + 5, place.y + 5)

    def test_styles_and_visibility(self):
        self.open(("text", "same text"), ("text", "same text"), ("code", "x = 1"))
        self.select(1, 0, 4)
        self.assertTrue(self.editor.bar.IsShown())
        self.click(1)
        # The first block with the same text does not change
        self.assertEqual([b.styles for b in self.editor.document.blocks], ["", "111100000", ""])
        self.check_screen()
        self.select(1, 2, 2)
        self.assertFalse(self.editor.bar.IsShown())
        self.select(2, 0, 3)
        self.assertFalse(self.editor.bar.IsShown())

    def test_letter_color(self):
        self.open(("text", "colors text"))
        self.select(0, 0, 6)
        opened = []
        with patch("ui.editor.show_menu", lambda window, items, point: opened.append(items)):
            self.click(6)
            self.click(0)
        choose(opened[0], "Red text")
        box, attr = self.editor.rows[0].box, wx.TextAttr()
        box.SetInsertionPoint(0)
        box.GetStyle(2, attr)
        self.assertEqual(attr.GetTextColour(), wx.Colour(DARK["red"]))
        # The color is stored together with the style
        self.editor.document.set_style(0, 0, BOLD, 0, 6)
        self.editor.sync()
        self.check_screen()
        choose(opened[1], "Heading 2")
        self.check(("h2", "colors text"))
        self.editor.undo()
        self.editor.undo()
        self.editor.undo()
        self.check(("text", "colors text"))
        self.assertEqual(self.editor.document.blocks[0].styles, "")


class CalloutTest(EditorCase):
    def test_change_icon(self):
        self.open(("callout", "attention"), ("text", ""))
        marker = self.editor.rows[0].marker
        self.assertEqual(marker.GetLabel(), "💡")
        with patch("ui.editor.pick_emoji", lambda window, on_pick, point: on_pick("🔥")):
            self.mouse(wx.wxEVT_LEFT_DOWN, marker)
        self.assertEqual((marker.GetLabel(), self.editor.document.blocks[0].icon), ("🔥", "🔥"))
        self.editor.undo()
        self.assertEqual(marker.GetLabel(), "💡")


class SimpleTableTest(EditorCase):
    def key(self, key, r, c, **keys):
        """Presses a key in the cell."""
        box = self.editor.rows[1].content.cells[r][c]
        box.SetFocus()
        event = wx.KeyEvent(wx.wxEVT_KEY_DOWN)
        event.SetEventObject(box)
        event.SetKeyCode(key)
        event.SetShiftDown(keys.get("shift", False))
        event.SetControlDown(keys.get("ctrl", False))
        box.GetEventHandler().ProcessEvent(event)

    def focused(self):
        return [
            (r, c)
            for r, line in enumerate(self.editor.rows[1].content.cells)
            for c, box in enumerate(line)
            if box.HasFocus()
        ]

    def open_table(self):
        self.open(("text", "top"), ("table", "a\tb\nc\td"), ("text", "sub"))

    def text(self):
        return self.editor.document.blocks[1].text

    def test_height_fits_text(self):
        self.open(("table", "a\tb\nc\td"))
        wx.Yield()
        row = self.editor.rows[0]
        self.assertLess(row.content.GetMinSize().height, 6 * row.box.GetCharHeight())

    def test_insert_from_menu(self):
        self.open(("text", ""))
        self.type(0, "/table")
        self.press(ENTER, 0)
        self.check(("table", "\t\n\t\n\t"), ("text", ""))
        self.assertTrue(self.editor.rows[0].content.cells[0][0].HasFocus())

    def test_typing_is_one_undo_step(self):
        self.open_table()
        box = self.editor.rows[1].content.cells[1][0]
        for letter in "xyz":
            box.WriteText(letter)
        self.assertEqual(self.text(), "a\tb\nxyzc\td")
        self.check_screen()
        self.editor.undo()
        self.check(("text", "top"), ("table", "a\tb\nc\td"), ("text", "sub"))

    def test_keys(self):
        self.open_table()
        self.key(TAB, 0, 1)
        self.assertEqual(self.focused(), [(1, 0)])
        self.key(TAB, 1, 0, shift=True)
        self.assertEqual(self.focused(), [(0, 1)])
        self.key(ENTER, 0, 1)
        self.assertEqual(self.focused(), [(1, 1)])
        self.key(TAB, 1, 1)  # a new row in the last cell
        self.assertEqual((self.text(), self.focused()), ("a\tb\nc\td\n\t", [(2, 0)]))
        self.check_screen()
        self.key(DOWN, 2, 0)
        self.assertTrue(self.editor.rows[2].box.HasFocus())
        self.key(UP, 0, 0)
        self.assertTrue(self.editor.rows[0].box.HasFocus())
        self.key(ESC, 0, 0)
        self.assertEqual(self.editor.selected, (1, 1))
        self.press(ENTER)
        self.assertEqual(self.focused(), [(0, 0)])

    def test_repeated_text_event_is_not_a_change(self):
        """Windows also sends a text event when a cell is painted."""
        self.open(("text", ""), ("table", "a\tb\nc"))
        box = self.editor.rows[1].content.cells[1][1]
        event = wx.CommandEvent(wx.wxEVT_TEXT, box.GetId())
        event.SetEventObject(box)
        box.GetEventHandler().ProcessEvent(event)
        self.assertEqual((self.text(), self.editor.document.undo_steps), ("a\tb\nc", []))

    def test_menu(self):
        self.open_table()
        table = self.editor.rows[1].content
        for path, expected in (
            (("Insert row below",), "a\tb\n\t\nc\td"),
            (("Insert column left",), "\ta\tb\n\t\t\n\tc\td"),
            (("Delete column",), "a\tb\n\t\nc\td"),
            (("Delete row",), "\t\nc\td"),
        ):
            choose(table.menu_items(0, 0), *path)
            self.assertEqual(self.text(), expected)
            self.check_screen()
        choose(table.menu_items(0, 0), "Header row")
        self.assertTrue(self.editor.document.blocks[1].header)
        self.assertEqual(table.cells[0][0].GetFont().GetWeight(), 700)

    def test_paste_into_cell_keeps_shape(self):
        self.open_table()
        self.clipboard = "x\ty\nz"
        self.key(ord("V"), 0, 0, ctrl=True)
        self.assertEqual(self.text(), "ax y z\tb\nc\td".replace("ax y z", "x y za"))
        self.check_screen()

    def test_long_cell_makes_row_taller(self):
        self.open_table()
        table = self.editor.rows[1].content
        before = table.GetSize().height
        table.cells[0][0].WriteText("long text " * 20)
        self.assertGreater(table.GetSize().height, before)
        self.check_screen()

    def test_type_change_removes_table(self):
        self.open_table()
        self.editor.select(1, 1)
        self.press("0", ctrl=True, shift=True)
        self.check(("text", "top"), ("text", "a\tb\nc\td"), ("text", "sub"))
        self.editor.undo()
        self.check_screen()


class ImageTest(EditorCase):
    def setUp(self):
        super().setUp()
        self.pages = FakePages()
        self.pages.images = self
        stream = io.BytesIO()
        wx.Image(400, 200).SaveFile(stream, wx.BITMAP_TYPE_PNG)
        self.data = stream.getvalue()

    def load(self, name):
        return self.data if name == "new" else None

    def add(self, data):
        return "new"

    def test_insert_and_resize(self):
        self.open(("text", ""))
        self.type(0, "/image")
        with patch("ui.editor.pick_image", lambda parent, images: "new"):
            self.press(ENTER, 0)
        self.check(("image", ""), ("text", ""))
        picture = self.editor.rows[0].content
        self.assertEqual(picture.size(), (400, 200))
        picture.on_edge(395)
        with (
            patch.object(picture, "CaptureMouse"),
            patch.object(picture, "HasCapture", lambda: True),
            patch.object(picture, "ReleaseMouse"),
        ):
            self.mouse(wx.wxEVT_LEFT_DOWN, picture, x=395)
            self.mouse(wx.wxEVT_MOTION, picture, x=self.editor.rows[0].content_width() // 2)
            self.mouse(wx.wxEVT_LEFT_UP, picture, x=0)
        self.assertEqual(self.editor.document.blocks[0].size, 50)
        self.assertAlmostEqual(picture.size()[1], self.editor.rows[0].content_width() / 4, delta=2)
        self.editor.undo()
        self.assertEqual(picture.size(), (400, 200))
        self.mouse(wx.wxEVT_LEFT_DOWN, picture, x=20)
        self.assertEqual(self.editor.selected, (0, 0))

    def test_cancelled_dialog(self):
        self.open(("text", ""))
        self.type(0, "/image")
        self.press(ENTER, 0)
        self.check(("text", ""))

    def test_paste_picture(self):
        self.open(("text", "text"))
        with patch("ui.editor.read_clipboard_picture", lambda: self.data):
            self.press("V", 0, cursor=4, ctrl=True)
        self.check(("text", "text"), ("image", ""), ("text", ""))

    def test_paste_picture_below_image(self):
        self.open(Block("image", image="old"))
        self.editor.select(0, 0)
        with patch("ui.editor.read_clipboard_picture", lambda: self.data):
            self.press("V", ctrl=True)
        self.assertEqual(
            [block.image for block in self.editor.document.blocks], ["old", "new", ""]
        )

    def test_too_big_picture(self):
        self.open(("text", ""))
        errors = []
        with (
            patch("ui.editor.read_clipboard_picture", lambda: self.data),
            patch("ui.editor.show_error", lambda parent, message: errors.append(message)),
            patch.object(self, "add", side_effect=ValueError("large")),
        ):
            self.press("V", 0, ctrl=True)
        self.assertEqual(len(errors), 1)
        self.check(("text", ""))

    def test_missing_image(self):
        self.open(Block("image", image="missing"))
        self.assertGreater(self.editor.rows[0].content.GetSize().height, 20)


class ReadonlyTest(EditorCase):
    def test_nothing_changes(self):
        self.open(("text", ""))
        editor = Editor(self.frame, self.count_change, readonly=True)
        editor.show(Document([Block("todo", "up"), Block("table", "a\tb"), Block()]))
        self.assertFalse(
            editor.rows[0].box.IsEditable() or editor.rows[1].content.cells[0][0].IsEditable()
        )
        self.assertEqual(editor.rows[2].box.hint_text, "")
        self.mouse(wx.wxEVT_LEFT_DOWN, editor.rows[0].marker)
        self.assertFalse(editor.document.blocks[0].checked)
        self.assertEqual(self.changes, 0)


class RestoreTest(EditorCase):
    def test_restore(self):
        self.open(("text", "new"), ("text", "b"))
        self.editor.restore([Block("h1", "old")])
        self.check(("h1", "old"))
        self.editor.undo()
        self.check(("text", "new"), ("text", "b"))
        self.editor.restore([])
        self.check(("text", ""))


class ClipboardTest(EditorCase):
    def test_copy_and_paste_blocks(self):
        self.open(
            Block("text", "a"),
            Block("toggle", "b", color="red", open=False),
            Block("bullet", "c", indent=1),
            Block(),
        )
        self.editor.select(1, 1)
        self.press("C", ctrl=True)
        self.assertEqual(self.clipboard, "- b\n    - c\n")
        self.editor.focus(3, 0)
        self.press("V", 3, ctrl=True)
        self.assertEqual(
            self.editor.document.blocks[3:5],
            [Block("toggle", "b", color="red", open=False), Block("bullet", "c", indent=1)],
        )
        self.assertTrue(self.editor.rows[3].box.HasFocus())
        self.check_screen()

    def test_cut_and_paste_after_selection(self):
        self.open(("text", "a"), ("text", "b"), ("text", "c"))
        self.editor.select(0, 0)
        self.press("X", ctrl=True)
        self.check(("text", "b"), ("text", "c"))
        self.editor.select(0, 0)
        self.press("V", ctrl=True)
        self.check(("text", "b"), ("text", "a"), ("text", "c"))
        self.editor.undo()
        self.check(("text", "b"), ("text", "c"))

    def test_paste_other_text(self):
        self.open(("text", "ab"))
        self.clipboard = "X"
        self.press("V", 0, cursor=1, ctrl=True)
        self.check(("text", "aXb"))
        self.clipboard = "# Header\n- point\nend"
        self.editor.rows[0].box.SetSelection(1, 2)
        self.press("V", 0, ctrl=True)
        self.check(
            ("text", "a"), ("h1", "Header"), ("bullet", "point"), ("text", "end"), ("text", "b")
        )
        self.editor.undo()
        self.check(("text", "aXb"))

    def test_paste_into_code(self):
        self.open(("code", ""))
        self.clipboard = "# a\n- b"
        self.press("V", 0, ctrl=True)
        self.check(("code", "# a\n- b"))

    def test_empty_clipboard(self):
        self.open(("text", "a"))
        self.press("V", 0, ctrl=True)
        self.editor.select(0, 0)
        self.press("V", ctrl=True)
        self.check(("text", "a"))


class ScreenTest(EditorCase):
    def test_undo_mixed_steps(self):
        self.open(("text", ""))
        self.type(0, "abcd")
        self.press(ENTER, 0, cursor=2)
        self.press("1", 1, ctrl=True, shift=True)
        self.press(UP, 1, alt=True)
        self.check(("h1", "cd"), ("text", "ab"))
        for expected in (
            [("text", "ab"), ("h1", "cd")],
            [("text", "ab"), ("text", "cd")],
            [("text", "abcd")],
            [("text", "")],
        ):
            self.editor.undo()
            self.check(*expected)
        self.editor.undo()
        for _ in range(4):
            self.editor.redo()
        self.check(("h1", "cd"), ("text", "ab"))

    def test_box_grows(self):
        self.open(("text", "long letter " * 60), ("text", "sub"))
        rows = self.editor.rows
        wide = rows[0].GetSize().height
        self.frame.SetSize((400, 600))
        self.editor.fit_all()
        self.assertGreater(rows[0].GetSize().height, wide)
        self.check_screen()

    def test_scrolls_to_cursor(self):
        self.open(("code", "x"))
        box = self.editor.rows[0].box
        box.set_cursor(1)
        for _ in range(60):
            self.press(ENTER, 0)
        self.check_cursor_visible(box)
        self.editor.focus(0, 0)
        self.check_cursor_visible(box)
        self.open(("text", ""))
        box = self.editor.rows[0].box
        box.WriteText("long text " * 700)
        self.check_cursor_visible(box)

    def check_cursor_visible(self, box):
        y = self.editor.ScreenToClient(
            box.ClientToScreen(box.PositionToCoords(box.GetInsertionPoint()))
        ).y
        self.assertGreaterEqual(y, 0)
        self.assertLess(y + 10, self.editor.GetClientSize().height)

    def test_page_and_theme_change(self):
        self.open(("text", "a"), ("todo", "b", True), ("code", "c"), ("divider", ""))
        self.editor.select(0, 1)
        self.editor.set_theme(DARK)
        self.assertEqual(self.editor.rows[2].box.GetBackgroundColour(), wx.Colour(DARK["code"]))
        self.check_screen()
        self.editor.show(Document([Block("h1", "new")]))
        self.check(("h1", "new"))
        self.editor.show(Document())
        self.check(("text", ""))
        self.assertEqual(self.changes, 0)

    def test_handle_only_under_mouse(self):
        self.open(("text", "a"), ("text", "b"))
        first, second = self.editor.rows
        self.assertFalse(first.handle.IsShown())
        inside = first.box.ClientToScreen((5, 5))
        for place, shown in ((inside, True), (second.box.ClientToScreen((5, 5)), False)):
            with patch("wx.GetMousePosition", return_value=place):
                self.mouse(wx.wxEVT_ENTER_WINDOW, first.box)
            self.assertEqual(first.handle.IsShown(), shown)

    def test_page_is_centered_and_limited(self):
        self.open(("text", "a"), ("text", "b"))
        for width in (400, 1400):
            self.frame.SetSize((width, 600))
            self.editor.fit_all()
            left, row_width = (
                self.editor.rows[0].GetPosition().x,
                self.editor.rows[0].GetSize().width,
            )
            text_left = left + HANDLES_WIDTH
            self.assertLessEqual(row_width - HANDLES_WIDTH, PAGE_WIDTH + 1)
            self.assertAlmostEqual(text_left, self.editor.room - left - row_width, delta=1)

    def test_title(self):
        self.pages = FakePages()
        self.open(("text", "a"))
        self.assertFalse(self.editor.title.IsShown())
        self.editor.show(self.editor.document, "Lesson")
        self.assertEqual(self.editor.title.GetValue(), "Lesson")
        # Opening does not count as changing the title
        self.assertEqual(self.pages.names, [])
        self.editor.title.SetValue("New\n name")  # a pasted line end becomes a space
        self.assertEqual(
            (self.editor.title.GetValue(), self.pages.names[-1]), ("New name", "New name")
        )
        self.press(UP, 0, cursor=0)
        self.assertTrue(self.editor.title.HasFocus())
        # The space above the title does nothing
        self.mouse(wx.wxEVT_LEFT_DOWN, self.editor, y=2)
        self.check(("text", "a"))
        self.assertEqual(self.changes, 0)

    def test_hints(self):
        self.open(("text", ""), ("h1", ""), ("text", "full"))
        rows = self.editor.rows
        self.editor.focus(2, 0)
        wx.Yield()
        self.assertEqual([row.box.hint.IsShown() for row in rows], [False, True, False])
        self.editor.focus(0, 0)
        wx.Yield()
        self.assertTrue(rows[0].box.hint.IsShown())
        self.type(0, "x")
        self.assertFalse(rows[0].box.hint.IsShown())

    def test_plus_opens_menu(self):
        self.open(("text", "a"), ("text", ""))
        # The empty block is used again
        self.mouse(wx.wxEVT_LEFT_DOWN, self.editor.rows[1].plus)
        self.check(("text", "a"), ("text", "/"))
        self.assertTrue(self.editor.menu.IsShown())
        self.press(wx.WXK_ESCAPE, 1)
        self.mouse(wx.wxEVT_LEFT_DOWN, self.editor.rows[0].plus)
        self.check(("text", "a"), ("text", "/"), ("text", "/"))

    def test_click_on_empty_space(self):
        self.open(("text", "a"), ("text", "b"))
        self.editor.focus(0, 0)
        self.mouse(wx.wxEVT_LEFT_DOWN, self.editor, x=2, y=self.editor.rows[0].GetPosition().y)
        self.assertTrue(self.editor.rows[0].box.HasFocus())
        self.mouse(wx.wxEVT_LEFT_DOWN, self.editor, y=500)
        self.assertTrue(self.editor.rows[1].box.HasFocus())

    def test_hidden_parts_are_not_built(self):
        """Long pages must open fast: a full text row creates only the marker and the text box."""
        self.open(("text", "a"), ("divider", ""))
        row, divider = self.editor.rows
        self.assertEqual(
            (list(row.GetChildren()), list(row.box.GetChildren())), ([row.marker, row.box], [])
        )
        self.assertTrue(divider.line.IsShown())
        self.editor.document.set_type(1, "text")
        self.editor.apply((1, 0))
        self.assertFalse(divider.line.IsShown())

    def test_scrollbar_only_for_long_page(self):
        self.open(("text", "a"))
        wx.Yield()
        width, place = self.editor.rows[0].GetSize().width, self.editor.rows[0].GetPosition().x
        # No scrollbar
        self.assertEqual(self.editor.GetClientSize().width, self.editor.GetSize().width)
        self.editor.apply(
            self.editor.document.insert_after(0, [Block(text="b") for _ in range(40)])
        )
        wx.Yield()
        self.assertLess(self.editor.GetClientSize().width, self.editor.GetSize().width)
        self.assertEqual(
            (self.editor.rows[0].GetSize().width, self.editor.rows[0].GetPosition().x),
            (width, place),
        )

    def test_missing_font_uses_next(self):
        self.assertEqual(face(("Missing Font", "Arial")), "Arial")
        self.assertEqual(face(("Missing Font",)), "")

    def test_text_color_after_type_change(self):
        self.open(("text", "text"), ("text", ""))
        self.editor.set_theme(DARK)
        for name, block_type in TYPES[:-1]:
            for i in (0, 1):
                self.editor.document.set_type(i, block_type)
                self.editor.sync()
                self.type(i, "a")
                attr = wx.TextAttr()
                self.editor.rows[i].box.GetStyle(0, attr)
                self.assertEqual(attr.GetTextColour(), wx.Colour(DARK["text"]), (block_type, i))

    def test_theme_colors(self):
        self.assertEqual(set(LIGHT), set(DARK))
        for name, color in COLOR_NAMES:
            self.assertIn(color, LIGHT)
            self.assertIn(color + "_back", LIGHT)


class RandomTest(EditorCase):
    seeds = range(6)

    def test_random_use(self):
        """Random keys, text and mouse; at each step the screen must stay equal to the document."""
        for seed in self.seeds:
            r = random.Random(seed)
            self.open(("text", "abc"), ("toggle", "d"), ("bullet", "e", False, 1), ("text", "f"))
            start = [Block(**vars(b)) for b in self.editor.document.blocks]
            for step in range(60):
                with self.subTest(seed=seed, step=step):
                    self.random_action(r)
                    self.check_screen()
            while self.editor.document.undo_steps:
                self.editor.undo()
            self.assertEqual(self.editor.document.blocks, start)
            self.check_screen()

    def random_action(self, r):
        editor = self.editor
        focused = [i for i, row in enumerate(editor.rows) if row.box.HasFocus()]
        i = None if editor.selected else focused[0] if focused else None
        if i is None and not editor.selected or r.random() < 0.2:  # click somewhere
            i = r.choice([n for n, shown in enumerate(editor.document.visible()) if shown])
            editor.focus(i, r.randint(0, len(editor.document.blocks[i].text)))
            return
        if r.random() < 0.1:
            shown = [row for row in editor.rows if row.IsShown()]
            self.drag(editor.rows.index(r.choice(shown)), r.randint(-20, 400))
        elif i is not None and r.random() < 0.4:
            box = editor.rows[i].box
            for letter in r.choice(
                ("a", "# ", "- ", "> ", "[] ", "---", "/cod", "/", " ", "😀", "ş", "**b**", "*")
            ):
                focused = [row.box for row in editor.rows if row.box.HasFocus()]
                (focused[0] if focused else box).WriteText(letter)
        else:
            key, ctrl, shift, alt = r.choice(
                (
                    (ENTER, 0, 0, 0),
                    (ENTER, 0, 0, 0),
                    (ENTER, 1, 0, 0),
                    (BACK, 0, 0, 0),
                    (BACK, 0, 0, 0),
                    (DELETE, 0, 0, 0),
                    (TAB, 0, 0, 0),
                    (TAB, 0, 1, 0),
                    (ESC, 0, 0, 0),
                    (UP, 0, 0, 0),
                    (DOWN, 0, 0, 0),
                    (UP, 0, 1, 0),
                    (DOWN, 0, 1, 0),
                    (UP, 0, 0, 1),
                    (DOWN, 0, 0, 1),
                    ("D", 1, 0, 0),
                    ("Z", 1, 0, 0),
                    ("Y", 1, 0, 0),
                    ("7", 1, 1, 0),
                    ("0", 1, 1, 0),
                    ("C", 1, 0, 0),
                    ("X", 1, 0, 0),
                    ("V", 1, 0, 0),
                    ("A", 1, 0, 0),
                    ("B", 1, 0, 0),
                    ("E", 1, 0, 0),
                    ("S", 1, 1, 0),
                )
            )
            if len(editor.rows) < 40 or key not in ("D", "V"):
                self.press(key, i, ctrl=bool(ctrl), shift=bool(shift), alt=bool(alt))


# A separate class, so that the two parts can run at the same time
class OtherRandomTest(RandomTest):
    seeds = range(6, 12)


if __name__ == "__main__":
    unittest.main()
