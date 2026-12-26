"""Tests the main window outside the screen with an in-memory database."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import wx

from core.csv_file import to_csv
from core.database import Database
from core.document import Block
from core.store import Store, StoreError
from tests import test_menu
from ui.main_frame import MainFrame
from ui.quick_find import QuickFind
from ui.theme import LIGHT, use_theme
from ui.trash_dialog import TrashDialog

app = wx.GetApp() or wx.App()


class FrameCase(unittest.TestCase):
    def setUp(self):
        self.errors, self.questions, self.yes = [], [], True
        for module in ("sidebar", "main_frame", "page_menu", "trash_dialog"):
            self.patch(
                f"ui.{module}.show_error", lambda parent, message: self.errors.append(message)
            )
            self.patch(f"ui.{module}.ask", self.ask)
        self.store = Store(":memory:")
        self.addCleanup(self.store.close)
        self.alpha = self.add("Alpha", Block(text="alpha text"))
        self.beta = self.add("Beta", Block(text="beta text"))
        self.inner = self.add("Inner", Block(text="inner text"), parent=self.alpha)
        self.open_frame()

    def patch(self, name, value):
        patcher = patch(name, value)
        patcher.start()
        self.addCleanup(patcher.stop)

    def ask(self, parent, message, yes):
        self.questions.append(message)
        return self.yes

    def add(self, title, *blocks, parent=None):
        page_id = self.store.add_page(parent, title)
        self.store.save_blocks(page_id, blocks)
        return page_id

    def open_frame(self):
        self.frame = MainFrame(self.store)
        self.frame.SetPosition((-3000, 0))
        self.addCleanup(self.close_frame)
        self.frame.ShowWithoutActivating()
        wx.Yield()

    def close_frame(self):
        for frame in wx.GetTopLevelWindows():
            if isinstance(frame, MainFrame):
                frame.timer.Stop()
                frame.Destroy()
        wx.Yield()

    def write(self, text):
        self.frame.document.set_text(0, text, len(text))
        self.frame.editor.sync()
        self.frame.on_editor_change()

    def text(self, page_id):
        return "\n".join(block.text for block in self.store.load_blocks(page_id))

    def title(self, page_id):
        return self.frame.page_titles()[page_id]


class PageTest(FrameCase):
    def test_open_and_save(self):
        self.assertEqual(self.frame.current_page_id, self.alpha)
        self.write("changed")
        self.assertTrue(self.frame.timer.IsRunning())
        self.assertTrue(self.frame.open_page(self.beta))
        self.assertEqual(self.text(self.alpha), "changed")
        self.assertEqual(self.text(self.beta), "beta text")

    def test_unreadable_page(self):
        """The text of the old page is not saved over a page that cannot be read."""
        with patch.object(self.store, "load_blocks", side_effect=StoreError("damaged")):
            self.assertFalse(self.frame.open_page(self.beta))
        self.assertEqual(len(self.errors), 1)
        self.assertEqual(self.frame.current_page_id, self.alpha)
        self.write("new text")
        self.frame.save_now()
        self.assertEqual((self.text(self.alpha), self.text(self.beta)), ("new text", "beta text"))

    def test_save_error(self):
        with patch.object(self.store, "save_blocks", side_effect=StoreError("locked")):
            self.write("urgent")
            self.assertFalse(self.frame.save_now())
            self.assertFalse(self.frame.save_now())
            self.assertFalse(self.frame.open_page(self.beta))
        # The dialog once, the text in the bar until saving works again
        self.assertEqual(len(self.errors), 1)
        self.assertIn("Could not save", self.frame.top_bar.error.GetLabel())
        self.assertEqual(self.frame.current_page_id, self.alpha)
        self.assertTrue(self.frame.save_now())
        self.assertEqual(self.frame.top_bar.error.GetLabel(), "")
        self.assertEqual(self.text(self.alpha), "urgent")

    def test_close_while_file_is_locked(self):
        with patch.object(self.frame.settings, "set", side_effect=StoreError("locked")):
            self.frame.Close()
        wx.Yield()
        self.assertFalse(self.frame, "the window must be gone")

    def test_exit_anyway_while_file_is_locked(self):
        self.write("urgent")
        with (
            patch.object(self.store, "save_blocks", side_effect=StoreError("locked")),
            patch.object(self.frame.settings, "set", side_effect=StoreError("locked")),
        ):
            self.yes = False
            self.frame.Close()
            self.assertTrue(self.frame.IsShown())
            self.yes = True
            self.frame.Close()
        wx.Yield()
        self.assertEqual(len(self.questions), 2)
        self.assertFalse(self.frame, "the window must be gone")

    def test_open_page_while_file_is_locked(self):
        with patch.object(self.frame.settings, "set", side_effect=StoreError("locked")):
            self.assertTrue(self.frame.open_page(self.beta))
        self.assertEqual(self.frame.sidebar.list.current, self.beta)

    def test_title(self):
        self.frame.editor.title.SetValue("New name")
        self.assertIn("New name", [row.title for row in self.frame.sidebar.list.rows])
        self.frame.pages_changed()  # an unsaved title is not overwritten by the old one
        self.assertEqual(self.title(self.alpha), "New name")
        self.assertEqual(self.frame.editor.title.GetValue(), "New name")

    def test_rename_and_move_keep_undo(self):
        self.write("changed")
        self.frame.sidebar.rename_page(self.alpha, "Other name")
        self.frame.sidebar.move_page(self.beta, self.alpha)
        self.assertEqual(self.frame.editor.title.GetValue(), "Other name")
        self.assertEqual(self.frame.current_page_id, self.alpha)  # a moved page is not opened
        self.frame.editor.undo()
        self.frame.save_now()
        self.assertEqual(self.text(self.alpha), "alpha text")

    def test_add_page(self):
        self.frame.sidebar.add_page(self.beta)
        new = self.frame.current_page_id
        self.assertEqual(self.title(new), "")
        self.assertEqual(self.frame.sidebar.list.path(new), [self.beta, new])
        # Called by the editor, the open page does not change
        linked = self.frame.create_page("Linked")
        self.assertEqual(self.frame.current_page_id, new)
        self.assertEqual(self.frame.sidebar.list.parents[linked], new)

    def test_delete(self):
        self.frame.open_page(self.inner)
        # The open page goes away together with its parent
        self.frame.sidebar.delete_page(self.alpha)
        self.assertEqual(self.frame.current_page_id, self.beta)
        self.yes = False
        self.frame.sidebar.delete_page(self.beta, confirm=True)
        self.assertEqual(len(self.questions), 1)
        self.assertIn(self.beta, self.frame.page_titles())

    def test_duplicate(self):
        data = self.frame.database_view.data
        data.save(self.alpha, Database.new())
        data.set_value(self.alpha, self.inner, 1, "Done")
        self.frame.sidebar.duplicate_page(self.alpha)
        copy = self.frame.current_page_id
        self.assertEqual(self.title(copy), "Alpha (copy)")
        self.assertEqual(self.frame.sidebar.list.children[None], [self.alpha, copy, self.beta])
        self.assertEqual(
            [(row.title, row.values) for row in data.rows(copy)], [("Inner", {1: "Done"})]
        )

    def test_empty(self):
        for page_id in (self.alpha, self.beta):
            self.frame.sidebar.delete_page(page_id)
        self.assertIsNone(self.frame.current_page_id)
        self.assertTrue(self.frame.empty.IsShown())
        self.assertFalse(self.frame.editor.IsShown())
        self.frame.undo("Undo")
        self.frame.sidebar.add_page()
        self.assertTrue(self.frame.editor.IsShown())

    def test_back_and_forward(self):
        for page_id in (self.beta, self.inner):
            self.frame.open_page(page_id)
        self.frame.sidebar.delete_page(self.beta)
        self.frame.go(-1)  # the deleted Beta is skipped
        self.assertEqual(self.frame.current_page_id, self.alpha)
        self.frame.go(-1)
        self.assertEqual(self.frame.current_page_id, self.alpha)
        self.frame.go(1)
        self.assertEqual(self.frame.current_page_id, self.inner)

    def test_page_after_going_back_is_remembered(self):
        self.frame.open_page(self.beta)
        self.frame.go(-1)
        self.frame.Destroy()
        self.open_frame()
        self.assertEqual(self.frame.current_page_id, self.alpha)
        self.assertEqual(self.store.recent()[0][0], self.alpha)

    def test_back_button_state(self):
        bar = self.frame.top_bar
        self.assertEqual((bar.back.IsEnabled(), bar.forward.IsEnabled()), (False, False))
        self.frame.open_page(self.beta)
        self.assertEqual((bar.back.IsEnabled(), bar.forward.IsEnabled()), (True, False))
        self.frame.go(-1)
        self.assertEqual((bar.back.IsEnabled(), bar.forward.IsEnabled()), (False, True))

    def test_remembered_state(self):
        self.frame.open_page(self.inner)
        self.frame.sidebar.set_width(320)
        self.frame._remember()
        self.frame.Destroy()
        self.open_frame()
        self.assertEqual(self.frame.current_page_id, self.inner)
        self.assertEqual(self.frame.sidebar.GetSize().width, 320)
        self.assertIn("Inner", [row.title for row in self.frame.sidebar.list.rows])

    def test_theme(self):
        self.write("unsaved")
        self.addCleanup(use_theme, "dark")
        with patch("ui.main_frame.MainFrame.Show"):
            self.frame.toggle_theme()
        self.assertEqual(self.text(self.alpha), "unsaved")
        self.open_frame()
        self.assertEqual(self.frame.editor.GetBackgroundColour(), wx.Colour(LIGHT["back"]))
        self.assertEqual(self.frame.sidebar.GetBackgroundColour(), wx.Colour(LIGHT["side"]))

    def test_theme_keeps_undo_and_visited_pages(self):
        self.addCleanup(use_theme, "dark")
        self.frame.open_page(self.beta)
        self.write("changed")
        old = self.frame
        old.toggle_theme()
        [self.frame] = [
            window
            for window in wx.GetTopLevelWindows()
            if isinstance(window, MainFrame) and window != old
        ]
        self.assertEqual(self.frame.current_page_id, self.beta)
        self.assertTrue(self.frame.top_bar.back.IsEnabled())
        self.frame.editor.undo()
        self.frame.save_now()
        self.assertEqual(self.text(self.beta), "beta text")
        self.frame.go(-1)
        self.assertEqual(self.frame.current_page_id, self.alpha)

    def test_favorite_and_path(self):
        self.frame.open_page(self.inner)
        self.frame.toggle_favorite()
        self.assertEqual(self.store.favorites(), [(self.inner, "Inner")])
        self.assertEqual(self.frame.top_bar.star.icon, "star_on")
        labels = [item.GetWindow().GetLabel() for item in self.frame.top_bar.path.GetChildren()]
        self.assertEqual(labels, ["Alpha", "/", "Inner"])

    def test_narrow_bar(self):
        """In a narrow window, a long path does not push out the error text and the buttons."""
        for _ in range(4):
            self.frame.sidebar.change(
                self.store.rename_page, self.frame.current_page_id, "long name " * 5
            )
            self.frame.sidebar.add_page(self.frame.current_page_id)
        self.frame.SetSize(self.frame.GetMinSize())
        bar = self.frame.top_bar
        bar.set_error("Could not save, trying again")
        self.assertGreaterEqual(bar.error.GetSize().width, bar.error.GetBestSize().width)
        self.assertLessEqual(bar.more.GetRect().right, bar.GetClientSize().width)

    def test_sidebar_toggle(self):
        self.frame.toggle_sidebar()
        self.assertFalse(self.frame.sidebar.IsShown())
        self.assertTrue(self.frame.top_bar.show_sidebar.IsShown())
        self.frame.toggle_sidebar()
        self.assertTrue(self.frame.sidebar.IsShown())


class DatabaseTest(FrameCase):
    def test_convert(self):
        menu = self.frame.page_menu
        menu.to_database()
        self.assertTrue(self.frame.database_view.IsShown())
        self.assertFalse(self.frame.editor.IsShown())
        self.assertIn(self.alpha, self.frame.sidebar.list.databases)
        self.yes = False
        menu.to_page()
        self.assertTrue(self.frame.is_database(self.alpha))
        self.yes = True
        menu.to_page()
        self.assertFalse(self.frame.is_database(self.alpha))
        self.assertEqual(self.frame.document.blocks[0].text, "alpha text")

    def test_undo_hidden_editor(self):
        """While a database is visible, Ctrl+Z does not change the page behind it."""
        self.write("changed")
        self.frame.database_view.data.save(self.beta, Database.new())
        self.frame.open_page(self.beta)
        self.frame.undo("Undo")
        self.assertFalse(self.frame.dirty)
        self.assertEqual((self.text(self.alpha), self.text(self.beta)), ("changed", "beta text"))

    def test_title(self):
        self.frame.page_menu.to_database()
        self.frame.database_title.SetValue("Homework")
        # Refreshes the list; the typed title must not be lost
        self.frame.database_view.new_row()
        self.assertEqual(self.title(self.alpha), "Homework")
        self.assertEqual(self.frame.database_title.GetValue(), "Homework")
        self.assertEqual(self.text(self.alpha), "alpha text")


class MenuTest(FrameCase):
    def test_items(self):
        labels = test_menu.labels(self.frame.page_menu.items())
        self.assertIn("Version history", labels)
        self.assertIn("2 words, 10 characters", labels)

    def test_backlinks(self):
        self.store.save_blocks(self.beta, [Block("page", "Alpha", page=self.alpha)])
        self.assertFalse(self.frame.editor.links.IsShown())
        self.frame.open_page(self.alpha)
        self.assertEqual(self.frame.editor.links.GetLabel(), "1 backlink")
        with patch(
            "ui.editor.show_menu", lambda window, items, point: test_menu.choose(items, "Beta")
        ):
            self.frame.editor.open_backlinks()
        self.assertEqual(self.frame.current_page_id, self.beta)

    def test_history(self):
        self.write("")
        self.frame.save_now()
        version = self.frame.history.versions(self.alpha)[-1][0]
        self.frame.editor.restore(self.frame.history.load(version))
        self.frame.save_now()
        self.assertEqual(self.text(self.alpha), "alpha text")

    def test_markdown(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "page.md"
            self.frame.page_menu.write_file(path, "# Ğüzel\n\n- point\n")
            self.frame.page_menu.read_file(path)
            self.assertEqual(self.frame.title, "Ğüzel")
            self.assertEqual(self.frame.document.blocks, [Block("bullet", "point")])
            path.write_bytes(b"\xff\xfe\xfa")
            count = len(self.frame.page_titles())
            self.frame.page_menu.read_file(path)
            self.assertEqual(len(self.errors), 1)
            self.assertEqual(len(self.frame.page_titles()), count)


class PropertyTest(FrameCase):
    def setUp(self):
        super().setUp()
        data = self.frame.database_view.data
        self.base = self.add("Homework")
        database = Database.new()
        for name, property_type in (
            ("Points", "number"),
            ("OK", "checkbox"),
            ("Tags", "multi_select"),
        ):
            database.add_property(
                name, property_type, ["a", "b"] if property_type == "multi_select" else None
            )
        data.save(self.base, database)
        self.row = self.add("Report", Block(text="inside"), parent=self.base)
        self.frame.pages_changed()
        self.frame.open_page(self.row)
        self.panel = self.frame.editor.properties
        self.panel.popup = lambda items, point: setattr(self, "menu", items)
        self.panel.pick_date = lambda stored, on_pick, point: on_pick("2027-01-05")
        self.panel.show_error = self.errors.append

    def values(self):
        return self.frame.database_view.data.rows(self.base)[0].values

    def write(self, n, text):
        self.panel.edit(n)
        self.panel.box.SetValue(text)

    def test_change_values(self):
        self.assertTrue(self.panel.IsShown())
        self.panel.edit(0)
        test_menu.choose(self.menu, "Done")
        self.panel.edit(1)
        self.write(2, "7,5")
        self.panel.commit()
        self.panel.edit(3)
        self.panel.edit(4)
        test_menu.choose(self.menu, "b")
        self.panel.ask_text = lambda title: "c"
        self.panel.edit(4)
        test_menu.choose(self.menu, "New option…")
        self.assertEqual(self.values(), {1: "Done", 2: "2027-01-05", 3: "7.5", 4: "1", 5: "b\nc"})
        self.panel.edit(3)
        self.assertNotIn(4, self.values())

    def test_half_written_value_is_kept(self):
        self.write(2, "12")
        self.frame.open_page(self.base)
        self.assertEqual(self.values(), {3: "12"})
        self.assertEqual(self.frame.database_view.rows[0].values, {3: "12"})
        self.frame.open_page(self.alpha)
        self.assertFalse(self.panel.IsShown())

    def test_value_is_kept_while_file_is_locked(self):
        self.write(2, "12")
        data = self.frame.database_view.data
        with patch.object(data, "set_value", side_effect=StoreError("locked")):
            self.assertFalse(self.frame.open_page(self.alpha))
            self.yes = False
            self.frame.Close()
            wx.Yield()
        self.assertEqual(len(self.questions), 1)
        self.assertGreaterEqual(len(self.errors), 1)
        self.assertEqual(self.frame.current_page_id, self.row)
        self.assertTrue(self.panel.box.IsShown())
        self.assertEqual(self.panel.box.GetValue(), "12")
        self.assertTrue(self.frame.open_page(self.alpha))
        self.assertEqual(self.values(), {3: "12"})

    def test_wrong_value(self):
        self.write(2, "on")
        self.panel.commit()
        wx.Yield()
        self.assertEqual((self.values(), len(self.errors)), ({}, 1))

    def test_late_menu_does_not_touch_other_page(self):
        self.panel.edit(0)
        self.frame.open_page(self.alpha)
        test_menu.choose(self.menu, "Done")
        self.assertEqual(self.values(), {})


class DatabaseChangesTest(FrameCase):
    def test_row_renamed_or_deleted_in_sidebar(self):
        base = self.add("Homework")
        self.frame.database_view.data.save(base, Database.new())
        first, second = self.add("a", parent=base), self.add("b", parent=base)
        self.frame.pages_changed()
        self.frame.open_page(base)
        self.frame.sidebar.rename_page(first, "new")
        wx.Yield()
        self.assertEqual([row.title for row in self.frame.database_view.rows], ["new", "b"])
        self.frame.sidebar.change(self.store.trash_page, second)
        wx.Yield()
        self.assertEqual([row.title for row in self.frame.database_view.rows], ["new"])


class CsvTest(FrameCase):
    def test_round_trip(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "Lessons.csv"
            path.write_text(
                "Name;Points;Date\nPython;10;5 January 2027\nEnglish;7,5;\n", encoding="utf-8-sig"
            )
            self.frame.page_menu.read_csv(path)
            self.assertEqual(self.frame.title, "Lessons")
            view = self.frame.database_view
            self.assertTrue(view.IsShown())
            self.assertEqual([p.type for p in view.database.properties], ["number", "date"])
            self.frame.page_menu.write_csv(path, to_csv(view.database, view.rows))
            self.assertEqual(path.read_bytes()[:3], b"\xef\xbb\xbf")
            self.assertEqual(path.read_text(encoding="utf-8-sig").split("\n")[2], "English,7.5,")
            path.write_text("", encoding="utf-8")
            self.frame.page_menu.read_csv(path)
            self.assertEqual(len(self.errors), 1)
        self.assertIn("Export CSV…", test_menu.labels(self.frame.page_menu.items()))


class PopupTest(FrameCase):
    def press(self, dialog, key):
        event = wx.KeyEvent(wx.wxEVT_CHAR_HOOK)
        event.SetKeyCode(key)
        dialog.on_key(event)

    def test_quick_find(self):
        dialog = QuickFind(self.frame, self.store, self.frame.sidebar.list)
        self.addCleanup(dialog.Destroy)
        dialog.EndModal = lambda code: None  # the window is not opened as a modal in the test
        self.assertEqual([page[0] for page in dialog.list.pages], [self.alpha])
        dialog.box.SetValue("TEXT")
        self.assertEqual(
            {page[1:3] for page in dialog.list.pages},
            {("Alpha", "alpha text"), ("Inner", "inner text"), ("Beta", "beta text")},
        )
        self.press(dialog, wx.WXK_DOWN)
        self.press(dialog, wx.WXK_RETURN)
        self.assertEqual(dialog.page_id, dialog.list.pages[1][0])
        dialog.box.SetValue("missing")
        self.assertEqual(dialog.message.GetLabel(), "No results")

    def test_delete_after_search(self):
        """A page opened from the search is also selected in the list.

        Delete does not delete another page.
        """
        self.frame.open_page(self.beta)
        pages = self.frame.sidebar.list
        self.assertEqual(pages.rows[pages.GetSelection()].id, self.beta)
        event = wx.KeyEvent(wx.wxEVT_KEY_DOWN)
        event.SetKeyCode(wx.WXK_DELETE)
        pages.GetEventHandler().ProcessEvent(event)
        self.assertEqual(list(self.frame.page_titles()), [self.alpha, self.inner])

    def test_question_keeps_popup_open(self):
        dialog = TrashDialog(self.frame, self.store)
        self.addCleanup(dialog.Destroy)
        closed = []
        dialog.close = lambda: closed.append(True)
        dialog.IsActive = lambda: False
        dialog.Disable()  # wx does this while a question box is open
        dialog.close_if_left()
        self.assertEqual(closed, [])
        dialog.Enable()
        dialog.close_if_left()
        self.assertEqual(closed, [True])

    def test_trash(self):
        self.frame.sidebar.delete_page(self.beta)
        self.frame.sidebar.delete_page(self.alpha)
        dialog = TrashDialog(self.frame, self.store)
        self.addCleanup(dialog.Destroy)
        dialog.box.SetValue("beta")
        self.assertEqual([page[0] for page in dialog.list.pages], [self.beta])
        self.press(dialog, wx.WXK_RETURN)
        self.assertIn(self.beta, self.frame.page_titles())
        dialog.box.SetValue("alpha")
        # Delete removes a letter while the cursor is in the text
        dialog.box.SetInsertionPointEnd()
        self.yes = False
        self.press(dialog, wx.WXK_DELETE)
        self.assertEqual(len(self.store.trashed_pages()), 2)
        self.yes = True
        self.press(dialog, wx.WXK_DELETE)
        self.assertEqual(self.store.trashed_pages(), [])
        self.assertTrue(dialog.changed)


if __name__ == "__main__":
    unittest.main()
