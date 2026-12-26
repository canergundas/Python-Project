"""Tests page password UI flows in MainFrame, Sidebar, TopBar, and QuickFind."""

import unittest
from datetime import date
from unittest.mock import patch

import wx
import wx.grid

from core.database import Database
from core.document import Block
from core.password import PasswordStore
from core.store import Store
from tests import test_menu
from ui.main_frame import MainFrame
from ui.quick_find import QuickFind
from ui.theme import use_theme

PNG = (
    b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
    b"\x08\x02\x00\x00\x00\x90wS\xde\x00\x00\x00\x0cIDATx\x9cc\xf8\xcf\xc0"
    b"\x00\x00\x03\x01\x01\x00\x18\xdd\x8d\xb0\x00\x00\x00\x00IEND\xaeB`\x82"
)

app = wx.GetApp() or wx.App()


class PasswordUiTest(unittest.TestCase):
    def setUp(self):
        self.errors = []
        for module in ("sidebar", "main_frame", "page_menu"):
            patcher = patch(
                f"ui.{module}.show_error",
                lambda parent, message: self.errors.append(message),
            )
            patcher.start()
            self.addCleanup(patcher.stop)

        self.store = Store(":memory:")
        self.addCleanup(self.store.close)
        self.locks = PasswordStore(self.store, iterations=1_000)

        self.alpha = self.add("Alpha", "alpha secret word")
        self.child = self.add("Child", "child secret word", parent=self.alpha)
        self.beta = self.add("Beta", "beta public word")

        self.frame = MainFrame(self.store, locks=self.locks)
        self.frame.SetPosition((-3000, 0))
        self.addCleanup(self.close_frame)
        self.frame.ShowWithoutActivating()
        wx.Yield()

    def add(self, title, text, parent=None):
        page_id = self.store.add_page(parent, title)
        self.store.save_blocks(page_id, [Block(text=text)])
        return page_id

    def close_frame(self):
        for frame in wx.GetTopLevelWindows():
            if isinstance(frame, MainFrame):
                frame.timer.Stop()
                frame.Destroy()
        wx.Yield()

    def test_set_password_saves_and_locks_immediately(self):
        self.frame.document.set_text(0, "unsaved secret", 14)
        self.frame.on_editor_change()
        with patch("ui.page_menu.ask_new_password", return_value="pass123"):
            self.frame.page_menu.set_password(self.alpha)

        self.assertTrue(self.frame.lock_view.IsShown())
        self.assertFalse(self.frame.editor.IsShown())
        self.assertEqual(self.store.load_blocks(self.alpha)[0].text, "unsaved secret")
        self.assertIn(self.alpha, self.frame.sidebar.list.locked)
        self.assertIn(self.child, self.frame.sidebar.list.locked)
        self.assertEqual(self.frame.sidebar.list.icon(self.alpha), "lock")
        self.assertEqual(self.frame.top_bar.lock_btn.icon, "lock")
        self.assertEqual(self.frame.top_bar.lock_btn.color, "yellow")

    def test_unlock_and_parent_lock_flow(self):
        self.locks.set_password(self.alpha, "pw")
        self.frame.sidebar.refresh()
        self.frame.open_page(self.child)

        self.assertTrue(self.frame.lock_view.IsShown())
        self.assertIn("Alpha", self.frame.lock_view.subtitle.GetLabel())

        self.frame.lock_view.box.SetValue("wrong")
        self.frame.lock_view.submit()
        self.assertTrue(self.frame.lock_view.error.IsShown())
        self.assertTrue(self.frame.lock_view.IsShown())

        self.frame.lock_view.box.SetValue("pw")
        self.frame.lock_view.submit()
        self.assertTrue(self.frame.editor.IsShown())
        self.assertEqual(self.frame.top_bar.lock_btn.icon, "unlock")
        self.assertEqual(self.frame.top_bar.lock_btn.color, "faint")

        self.frame.open_page(self.alpha)
        self.assertEqual(self.frame.top_bar.lock_btn.icon, "unlock")
        self.assertEqual(self.frame.top_bar.lock_btn.color, "accent")

    def test_database_rows_locked_with_parent(self):
        data = self.frame.database_view.data
        data.save(self.alpha, Database.new())
        self.locks.set_password(self.alpha, "dbpw")
        self.frame.sidebar.refresh()
        self.frame.open_page(self.child)
        self.assertTrue(self.frame.lock_view.IsShown())
        self.assertFalse(self.frame.editor.IsShown())
        self.assertFalse(self.frame.database_view.IsShown())

    def test_locked_page_guards_and_menus(self):
        self.locks.set_password(self.alpha, "pw")
        self.frame.sidebar.refresh()
        self.frame.open_page(self.alpha)

        self.assertEqual(test_menu.labels(self.frame.page_menu.items()), ["Unlock…"])
        with patch("ui.sidebar.show_menu") as shown:
            self.frame.sidebar.page_menu(self.alpha)
        self.assertEqual(test_menu.labels(shown.call_args.args[1]), ["Unlock…"])

        self.frame.sidebar.add_page(self.alpha)
        self.frame.sidebar.rename_page(self.alpha, "Hacked")
        self.frame.sidebar.delete_page(self.alpha)
        self.frame.sidebar.duplicate_page(self.alpha)
        self.frame.sidebar.move_page(self.child, None)
        self.frame.sidebar.move_page(self.beta, self.alpha)

        self.assertEqual(len(self.errors), 6)
        self.assertEqual(self.frame.page_titles()[self.alpha], "Alpha")
        self.assertEqual(self.frame.sidebar.list.parents[self.child], self.alpha)
        self.assertIsNone(self.frame.sidebar.list.parents[self.beta])

    def test_quick_find_and_backlinks_hide_locked_content(self):
        self.store.save_blocks(
            self.alpha, [Block(text="alpha secret word"), Block("page", "Beta", page=self.beta)]
        )
        self.locks.set_password(self.alpha, "pw")
        self.frame.sidebar.refresh()
        self.frame.open_page(self.beta)
        self.assertEqual(self.frame.backlinks(), [])

        dialog = QuickFind(self.frame, self.store, self.frame.sidebar.list, self.locks)
        self.addCleanup(dialog.Destroy)
        dialog.box.SetValue("secret")
        self.assertEqual(dialog.list.pages, [])

        dialog.box.SetValue("child")
        self.assertEqual([page[0] for page in dialog.list.pages], [self.child])
        self.assertEqual(dialog.list.pages[0][2], "Alpha")

        self.locks.unlock(self.alpha, "pw")
        dialog.box.SetValue("secret")
        self.assertEqual({page[0] for page in dialog.list.pages}, {self.alpha, self.child})

    def test_lock_page_lock_all_and_theme_switch(self):
        self.addCleanup(use_theme, "dark")
        self.locks.set_password(self.alpha, "pw")
        self.locks.unlock(self.alpha, "pw")
        self.frame.sidebar.refresh()
        self.frame.open_page(self.alpha)
        self.assertTrue(self.frame.editor.IsShown())

        old = self.frame
        old.toggle_theme()
        [self.frame] = [
            window
            for window in wx.GetTopLevelWindows()
            if isinstance(window, MainFrame) and window != old
        ]
        self.assertTrue(self.frame.editor.IsShown())
        self.assertTrue(self.locks.is_unlocked(self.alpha))

        self.frame.document.set_text(0, "saved before lock", 17)
        self.frame.on_editor_change()
        self.frame.lock_page(self.alpha)
        self.assertTrue(self.frame.lock_view.IsShown())
        self.assertEqual(self.store.load_blocks(self.alpha)[0].text, "saved before lock")

        self.locks.unlock(self.alpha, "pw")
        self.frame.open_page(self.alpha)
        self.frame.lock_all()
        self.assertTrue(self.frame.lock_view.IsShown())
        self.assertEqual(self.locks.unlocked_ids(), set())

    def test_database_locked_row_guards_all_views(self):
        # Alpha becomes a database; Child is a directly locked row;
        # Folder is an unlocked row containing a locked subpage Secret.
        folder = self.add("Folder", "folder public text", parent=self.alpha)
        secret = self.add("Secret", "nested secret", parent=folder)
        image = self.frame.images.add(PNG)
        self.store.save_blocks(
            self.child, [Block(text="child secret body"), Block("image", image=image)]
        )
        view = self.frame.database_view
        view.data.save(self.alpha, Database.new())
        view.data.set_value(self.alpha, self.child, 1, "To do")
        view.data.set_value(self.alpha, self.child, 2, "2027-01-05")
        view.data.set_value(self.alpha, folder, 2, "2027-01-05")
        self.locks.set_password(self.child, "pw1")
        self.locks.set_password(secret, "pw2")
        self.frame.sidebar.refresh()
        self.frame.open_page(self.alpha)

        db_errors = []
        shown_menus = []
        view.show_error = db_errors.append
        view.popup = lambda items, point=None: shown_menus.append(items)
        view.confirm = lambda message: True

        child_row = next(r for r in view.rows if r.id == self.child)
        folder_row = next(r for r in view.rows if r.id == folder)

        # Across all 5 views: locked row menu only offers "Unlock…", icons show "lock",
        # and neither a locked row nor a row with a locked subpage can be deleted.
        for mode in ("table", "board", "calendar", "list", "gallery"):
            view.set_view(mode)
            wx.Yield()
            if mode == "calendar":
                view.calendar.go(date(2027, 1, 15))
            shown_menus.clear()
            view.row_menu(child_row)
            self.assertEqual(test_menu.labels(shown_menus[-1]), ["Unlock…"])

            view.delete_row(child_row)
            view.delete_row(folder_row)
            self.assertIn(self.child, self.frame.page_titles())
            self.assertIn(folder, self.frame.page_titles())
            self.assertIn(secret, self.frame.page_titles())

            if mode == "table":
                idx = next(i for i, r in enumerate(view.rows) if r.id == self.child)
                self.assertEqual(view.grid.icons[idx], "lock")
                for col in range(view.grid.GetNumberCols()):
                    self.assertTrue(view.grid.IsReadOnly(idx, col))
                # Editing title or option cells on the locked row is rejected.
                view.grid.SetCellValue(idx, 0, "Hacked")
                view.on_cell(
                    wx.grid.GridEvent(
                        view.grid.GetId(), wx.grid.wxEVT_GRID_CELL_CHANGED, view.grid, idx, 0
                    )
                )
                self.assertEqual(view.grid.GetCellValue(idx, 0), "Child")
                self.assertEqual(self.frame.page_titles()[self.child], "Child")
                view.choose_value(idx, 1)
            elif mode == "board":
                view.move(self.child, "Done")
                self.assertEqual(
                    next(r for r in view.data.rows(self.alpha) if r.id == self.child).value(1),
                    "To do",
                )
            elif mode == "calendar":
                self.assertEqual(view.calendar.icons.get(self.child), "lock")
                view.set_day(child_row, date(2027, 1, 20))
                self.assertEqual(
                    next(r for r in view.data.rows(self.alpha) if r.id == self.child).value(2),
                    "2027-01-05",
                )
            elif mode == "list":
                idx = next(i for i, r in enumerate(view.rows) if r.id == self.child)
                self.assertEqual(view.lists[0][0].cards[idx][2], "lock")
            elif mode == "gallery":
                idx = next(i for i, r in enumerate(view.rows) if r.id == self.child)
                self.assertEqual(view.gallery.cards[idx][2], "lock")
                self.assertNotIn(self.child, view.gallery.previews)
                self.assertNotIn(self.child, view.gallery.covers)
                self.assertIn(folder, view.gallery.previews)

        self.assertGreaterEqual(len(db_errors), 14)

        # Choosing "Unlock…" opens LockView for the locked row.
        view.row_menu(child_row)
        test_menu.choose(shown_menus[-1], "Unlock…")
        wx.Yield()
        self.assertTrue(self.frame.lock_view.IsShown())
        self.assertEqual(self.frame.current_page_id, self.child)

        # Unlocking restores gallery preview/cover, and lock_all hides them again immediately.
        self.locks.unlock(self.child, "pw1")
        self.frame.open_page(self.alpha)
        self.assertIn(self.child, view.gallery.previews)
        self.assertIn(self.child, view.gallery.covers)

        self.frame.lock_all()
        self.assertNotIn(self.child, view.gallery.previews)
        self.assertNotIn(self.child, view.gallery.covers)


if __name__ == "__main__":
    unittest.main()
