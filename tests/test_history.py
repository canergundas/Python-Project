import sqlite3
import unittest
from datetime import datetime, timedelta

import wx

from core.document import Block
from core.history import LIMIT, MINUTES, History
from core.styles import BOLD, change_style
from ui.history_dialog import HistoryDialog

T0 = datetime(2026, 12, 25, 14, 30)


def make_db():
    db = sqlite3.connect(":memory:")
    db.execute("PRAGMA foreign_keys = ON")
    db.execute("CREATE TABLE page (id INTEGER PRIMARY KEY, title TEXT)")
    db.execute("INSERT INTO page (id, title) VALUES (1, 'a'), (2, 'b')")
    db.commit()
    return db


def text(*lines):
    return [Block(text=line) for line in lines]


class HistoryTest(unittest.TestCase):
    def setUp(self):
        self.db = make_db()
        self.history = History(self.db)

    def tearDown(self):
        self.db.close()

    def test_same_content_adds_nothing(self):
        self.history.add(1, text("a"), T0)
        self.history.add(1, text("a"), T0 + timedelta(hours=1))
        self.assertEqual(len(self.history.versions(1)), 1)

    def test_wiping_within_ten_minutes_keeps_good_version(self):
        self.history.add(1, text("a"), T0)
        self.history.add(1, text(""), T0 + timedelta(minutes=MINUTES - 1))
        versions = self.history.versions(1)
        self.assertEqual(len(versions), 1)
        self.assertEqual(versions[0][1], T0)
        self.assertEqual(self.history.load(versions[0][0]), text("a"))

    def test_exactly_ten_minutes_adds_new_version(self):
        self.history.add(1, text("a"), T0)
        self.history.add(1, text("b"), T0 + timedelta(minutes=MINUTES))
        self.assertEqual(len(self.history.versions(1)), 2)

    def test_typing_for_an_hour_gives_several_versions(self):
        for minute in range(60):
            self.history.add(1, text(f"text {minute}"), T0 + timedelta(minutes=minute))
        self.assertEqual(len(self.history.versions(1)), 6)  # minutes 0, 10, 20, 30, 40, 50

    def test_limit_deletes_oldest_of_only_that_page(self):
        self.history.add(2, text("other page"), T0)
        for i in range(LIMIT + 5):
            self.history.add(1, text(str(i)), T0 + timedelta(minutes=MINUTES * i))
        versions = self.history.versions(1)
        self.assertEqual(len(versions), LIMIT)
        self.assertEqual(self.history.load(versions[-1][0]), text("5"))
        self.assertEqual(len(self.history.versions(2)), 1)

    def test_round_trip_keeps_all_fields(self):
        block = Block(
            "todo",
            "Çöğşıü 🎉",
            checked=True,
            indent=2,
            color="red_back",
            open=False,
            styles=change_style("Çöğşıü 🎉", "", 0, 6, BOLD, True),
        )
        self.history.add(1, [block], T0)
        version_id = self.history.versions(1)[0][0]
        self.assertEqual(self.history.load(version_id), [block])

    def test_deleting_page_deletes_its_versions(self):
        self.history.add(1, text("a"), T0)
        self.history.add(2, text("b"), T0)
        self.db.execute("DELETE FROM page WHERE id = 1")
        self.assertEqual(self.history.versions(1), [])
        self.assertEqual(len(self.history.versions(2)), 1)

    def test_failed_write_keeps_old_state(self):
        for i in range(LIMIT):
            self.history.add(1, text(str(i)), T0 + timedelta(minutes=MINUTES * i))
        before = self.history.versions(1)
        # If the new version is added but the old one cannot be deleted, adding must be undone too.
        self.db.execute(
            "CREATE TRIGGER fail BEFORE DELETE ON version BEGIN SELECT RAISE(ABORT, 'boom'); END"
        )
        with self.assertRaises(sqlite3.Error):
            self.history.add(1, text("new"), T0 + timedelta(minutes=MINUTES * (LIMIT + 1)))
        self.assertEqual(self.history.versions(1), before)


class HistoryDialogTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = wx.GetApp() or wx.App()

    def setUp(self):
        self.dialogs = []

    def tearDown(self):
        for dialog in self.dialogs:
            dialog.Destroy()

    def open(self, history):
        dialog = HistoryDialog(None, history, 1)
        dialog.Move((-3000, 0))  # must not appear on the screen; ShowModal is not called
        self.dialogs.append(dialog)
        return dialog

    def select(self, dialog, index):
        dialog.list.SetSelection(index)
        dialog.list.ProcessWindowEvent(wx.CommandEvent(wx.wxEVT_LISTBOX, dialog.list.GetId()))

    def test_no_versions(self):
        dialog = self.open(History(make_db()))
        self.assertEqual(dialog.list.GetItemCount(), 0)
        self.assertTrue(dialog.message.IsShown())
        self.assertFalse(dialog.restore.IsEnabled())

    def test_three_versions_show_newest_first(self):
        history = History(make_db())
        history.add(1, text("old"), T0)
        history.add(1, text("middle"), T0 + timedelta(minutes=10))
        history.add(1, text("new"), T0 + timedelta(minutes=20))
        dialog = self.open(history)
        self.assertEqual(dialog.list.GetItemCount(), 3)
        self.assertEqual(dialog.list.cards[0][0], "2026-12-25 14:50")
        self.assertEqual(dialog.list.GetSelection(), 0)
        self.assertEqual(dialog.preview.document.blocks, text("new"))
        self.assertTrue(dialog.restore.IsEnabled())

    def test_selection_changes_preview_and_chosen_blocks(self):
        history = History(make_db())
        history.add(1, text("old"), T0)
        history.add(1, text("new"), T0 + timedelta(minutes=10))
        dialog = self.open(history)
        self.select(dialog, 1)
        self.assertEqual(dialog.preview.document.blocks, text("old"))
        self.assertEqual(dialog.chosen_blocks(), text("old"))

    def test_escape_closes(self):
        dialog = self.open(History(make_db()))
        pressed = []
        dialog.Bind(wx.EVT_BUTTON, lambda event: pressed.append(event.GetId()))
        for key in (wx.WXK_DOWN, wx.WXK_ESCAPE):
            event = wx.KeyEvent(wx.wxEVT_CHAR_HOOK)
            event.SetKeyCode(key)
            dialog.ProcessWindowEvent(event)
        self.assertEqual(pressed, [wx.ID_CANCEL])


if __name__ == "__main__":
    unittest.main()
