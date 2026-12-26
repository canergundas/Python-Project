"""Tests the database view in a real window outside the screen by sending events."""

import random
import unittest
from datetime import date
from unittest.mock import patch

import wx
import wx.grid

from core.database import TITLE, Database, parse_value, show_value
from core.store import Store, StoreError
from tests import test_menu
from ui.database_view import TYPE_NAMES, UNTITLED, VIEW_NAMES, DatabaseView, split_options
from ui.table import open_button, tag_color
from ui.theme import DARK, LIGHT

app = wx.GetApp() or wx.App()


class ViewCase(unittest.TestCase):
    def setUp(self):
        self.store = Store(":memory:")
        self.addCleanup(self.store.close)
        self.page = self.store.add_page(None, "Database")
        self.opened, self.changes, self.errors, self.menu = [], 0, [], []
        self.answers, self.yes = [], True
        self.frame = wx.Frame(None, size=(800, 500), pos=(-3000, 0))
        self.addCleanup(self.frame.Destroy)
        self.view = DatabaseView(self.frame, self.store, self.opened.append, self.count_change)
        self.view.ask_text = lambda title, value="": self.answers.pop(0)
        self.view.confirm = lambda message: self.yes
        self.view.show_error = self.errors.append
        self.view.popup = lambda items, point=None: setattr(self, "menu", items)
        self.view.pick_date = lambda stored, on_pick, point: on_pick(self.answers.pop(0))
        self.frame.ShowWithoutActivating()

    def count_change(self):
        self.changes += 1

    def open(self, *titles, view="table"):
        database = Database.new()
        database.view = view
        self.view.data.save(self.page, database)
        ids = [self.store.add_page(self.page, title) for title in titles]
        self.view.show(self.page)
        self.frame.Layout()
        return ids

    # --- Acting like a user ---

    def run_later(self):
        app.ProcessPendingEvents()

    def click(self, button):
        event = wx.CommandEvent(wx.wxEVT_BUTTON, button.GetId())
        event.SetEventObject(button)
        button.GetEventHandler().ProcessEvent(event)
        self.run_later()

    def choose(self, *labels):
        """Chooses from the last opened menu, following its submenus."""
        test_menu.choose(self.menu, *labels)
        self.run_later()

    def choose_view(self, view):
        self.click(self.view.tabs[[v for name, v in VIEW_NAMES].index(view)])

    def edit(self, r, c, value):
        """Opens the cell's own editor and types the value.

        For a select cell, chooses from the menu.
        """
        grid = self.view.grid
        if grid.is_choice(c):
            if grid.columns[c].type == "date":
                self.answers = [parse_value(grid.columns[c], value)]
                self.view.choose_value(r, c)
                self.run_later()
            elif value or grid.GetCellValue(r, c):
                self.view.choose_value(r, c)
                self.choose(value or "Clear")
            return
        grid.SetGridCursor(r, c)
        grid.EnableCellEditControl()
        editor = grid.GetCellEditor(r, c)
        control = editor.GetControl()
        if isinstance(control, wx.CheckBox):
            control.SetValue(value == "1")
        else:
            control.SetValue(value)
        editor.DecRef()
        grid.DisableCellEditControl()
        self.run_later()

    def label(self, kind, r, c):
        grid = self.view.grid
        grid.GetEventHandler().ProcessEvent(wx.grid.GridEvent(grid.GetId(), kind, grid, r, c))
        self.run_later()

    def sort_click(self, c):
        self.label(wx.grid.wxEVT_GRID_LABEL_LEFT_CLICK, -1, c)

    def header(self, c):
        self.label(wx.grid.wxEVT_GRID_LABEL_RIGHT_CLICK, -1, c)

    def send(self, box, event):
        event.SetEventObject(box)
        box.GetEventHandler().ProcessEvent(event)
        self.run_later()

    def point(self, box, i):
        """The middle of row i (in the coordinates of the box)."""
        height = next(y for y in range(200) if box.row_at((5, y)) == 0)
        step = (
            next((y for y in range(height, 200) if box.row_at((5, y)) == 1), height + 16) - height
        )
        return wx.Point(5, height + step * i + step // 2)

    def mouse(self, box, kind, point):
        event = wx.MouseEvent(kind)
        event.SetPosition(point)
        self.send(box, event)

    def drag(self, source, i, target):
        box, other = self.view.lists[source][0], self.view.lists[target][0]
        start = self.point(box, i)
        end = box.ScreenToClient(other.ClientToScreen((5, 5))) if source != target else start
        self.view.pressed = None
        self.mouse(box, wx.wxEVT_LEFT_DOWN, start)
        self.mouse(box, wx.wxEVT_LEFT_UP, end)

    def context(self, box, i):
        box.SetSelection(i)
        self.send(box, wx.ContextMenuEvent(wx.wxEVT_CONTEXT_MENU, box.GetId(), wx.DefaultPosition))

    # --- Checks ---

    def database(self):
        return self.view.data.load(self.page)

    def expected(self):
        database = self.database()
        return database, database.visible_rows(self.view.data.rows(self.page))

    def cells(self):
        grid = self.view.grid
        return [
            [grid.GetCellValue(r, c) for c in range(grid.GetNumberCols())]
            for r in range(grid.GetNumberRows())
        ]

    def chips(self):
        return [chip.GetLabel() for chip in self.view.filter_bar.chips]

    def cards(self):
        return [[title for title, *values in box.cards] for box, r, o in self.view.lists]

    def check_screen(self):
        """The screen must match the stored data exactly."""
        database, rows = self.expected()
        self.assertEqual(self.view.database, database)
        self.assertEqual(
            [v for tab, (name, v) in zip(self.view.tabs, VIEW_NAMES) if tab.active],
            [database.view],
        )
        self.assertEqual(
            len(self.view.filter_bar.chips), len(database.sorts) + len(database.filters)
        )
        self.assertEqual(self.view.grid.IsShown(), database.view == "table")
        self.assertEqual(self.view.board.IsShown(), database.view in ("list", "board"))
        self.assertEqual(self.view.gallery.IsShown(), database.view == "gallery")
        self.assertEqual(
            self.view.calendar.IsShown(),
            database.view == "calendar" and database.date_property() is not None,
        )
        if database.view == "table":
            columns = [database.property(TITLE)] + database.properties
            self.assertEqual(
                self.cells(),
                [
                    [
                        row.value(p.id)
                        if p.type in ("checkbox", "text", "multi_select") or p.id == TITLE
                        else show_value(p, row.value(p.id))
                        for p in columns
                    ]
                    for row in rows
                ],
            )
            self.assertEqual(
                [self.view.grid.GetColLabelValue(c) for c in range(len(columns))],
                [p.name for p in columns],
            )
        elif database.view == "list":
            self.assertEqual(self.cards(), [[row.title or UNTITLED for row in rows]])
        elif database.view == "gallery":
            self.assertEqual(
                [card[0] for card in self.view.gallery.cards],
                [row.title or UNTITLED for row in rows],
            )
        elif database.view == "calendar":
            month = self.view.calendar.month
            if database.date_property():
                self.assertEqual(
                    self.view.calendar.weeks, database.month(rows, month.year, month.month)
                )
        elif database.group_property():
            groups = database.groups(rows)
            self.assertEqual(
                [option for b, r, option in self.view.lists], [option for option, r in groups]
            )
            self.assertEqual(
                self.cards(), [[row.title or UNTITLED for row in r] for o, r in groups]
            )
        else:
            self.assertEqual(self.view.lists, [])
            self.assertIn("Select", self.view.message.GetLabel())


class TableTest(ViewCase):
    def test_not_a_database(self):
        self.view.show(self.page)
        self.assertFalse(self.view.new_button.IsEnabled())
        self.assertTrue(self.view.message.IsShown())
        self.assertFalse(self.view.grid.IsShown())

    def test_empty_and_new_row(self):
        self.open()
        self.assertEqual(self.cells(), [])
        self.check_screen()
        self.click(self.view.new_button)
        self.assertEqual((self.changes, len(self.cells())), (1, 1))
        self.check_screen()

    def test_edit_every_type(self):
        (row,) = self.open("a")
        for name, property_type in (("Number", "number"), ("Note", "text"), ("OK", "checkbox")):
            self.click(self.view.property_button)
            self.answers = [name]
            self.choose({t: n for n, t in TYPE_NAMES}[property_type])
        for c, value in (
            (0, "New name"),
            (1, "Done"),
            (2, "31.12.2026"),
            (3, "3,5"),
            (4, "İğne"),
            (5, "1"),
        ):
            self.edit(0, c, value)
            self.check_screen()
        self.assertEqual(
            self.view.data.rows(self.page)[0].values,
            {1: "Done", 2: "2026-12-31", 3: "3.5", 4: "İğne", 5: "1"},
        )
        self.assertEqual(
            self.cells(), [["New name", "Done", "31 December 2026", "3.5", "İğne", "1"]]
        )
        self.assertEqual(self.changes, 1)
        self.edit(0, 5, "")
        self.edit(0, 1, "")
        self.assertNotIn(5, self.view.data.rows(self.page)[0].values)
        self.check_screen()

    def test_invalid_input_keeps_old_value(self):
        self.open("a")
        self.view.database.add_property("Points", "number")
        self.view.save()
        self.run_later()
        self.edit(0, 3, "5")
        self.edit(0, 3, "five")
        self.assertEqual(len(self.errors), 1)
        self.assertEqual(self.cells()[0][3], "5")
        self.check_screen()

    def test_open_edit_saved_on_page_change(self):
        self.open("a")
        self.view.grid.SetGridCursor(0, 0)
        self.view.grid.EnableCellEditControl()
        editor = self.view.grid.GetCellEditor(0, 0)
        editor.GetControl().SetValue("half")
        editor.DecRef()
        self.view.show(self.store.add_page(None, "other"))
        self.run_later()
        self.assertEqual(self.view.data.rows(self.page)[0].title, "half")

    def test_sort_by_header(self):
        self.open("ş", "s", "z")
        for expected, mark in (
            (["s", "ş", "z"], "↑ Name"),
            (["z", "ş", "s"], "↓ Name"),
            (["ş", "s", "z"], ""),
        ):
            self.sort_click(0)
            self.assertEqual([row[0] for row in self.cells()], expected)
            self.assertEqual(self.chips(), [mark] if mark else [])
            self.check_screen()

    def test_sort_menu(self):
        self.open("b", "a")
        self.click(self.view.sort_button)
        self.choose("Name", "Ascending")
        self.assertEqual([row[0] for row in self.cells()], ["a", "b"])
        self.choose("Name", "Descending")
        self.assertEqual([row[0] for row in self.cells()], ["b", "a"])
        self.click(self.view.sort_button)
        self.choose("Remove sorts")
        self.assertEqual(self.database().sorts, [])
        self.check_screen()

    def test_filter_menu(self):
        self.open("Irmak", "apple")
        self.edit(0, 1, "Done")
        self.click(self.view.filter_button)
        self.answers = ["ırm"]
        self.choose("Name", "contains")
        self.assertEqual([row[0] for row in self.cells()], ["Irmak"])
        self.assertEqual(self.chips(), ["Name contains ırm"])
        for path, titles in (
            (("Status", "is", "Done"), ["Irmak"]),
            (("Status", "is empty"), ["apple"]),
            (("Status", "is not empty"), ["Irmak"]),
            (("Status", "is not", "Done"), ["apple"]),
        ):
            self.click(self.view.filter_button)
            self.choose("Remove filters")
            self.assertEqual([row[0] for row in self.cells()], ["Irmak", "apple"])
            self.click(self.view.filter_button)
            self.choose(*path)
            self.assertEqual([row[0] for row in self.cells()], titles)
            self.check_screen()
        self.click(self.view.filter_button)
        self.choose("Remove filters")
        self.edit(0, 2, "1.6.2026")
        self.click(self.view.filter_button)
        for operator, text, count in (
            ("less than", "2.6.2026", 1),
            ("greater than", "2026-06-01", 0),
        ):
            self.answers = [text]
            self.choose("Date", operator)
            self.assertEqual(len(self.cells()), count)
        before = self.database().filters
        for answer in ("damaged", None, " "):
            self.answers = [answer]
            self.choose("Date", "is")
        self.assertEqual((self.database().filters, len(self.errors)), (before, 1))

    def test_several_filters_and_sorts(self):
        self.open("a1", "b1", "a2", "a3")
        self.view.database.properties[0].options = ["x", "y"]
        self.view.save()
        self.run_later()
        for r, option in ((0, "x"), (2, "x"), (3, "y")):
            self.edit(r, 1, option)
        self.click(self.view.filter_button)
        self.answers = ["a"]
        self.choose("Name", "contains")
        self.click(self.view.filter_button)
        self.choose("Status", "is", "x")
        self.assertEqual([row[0] for row in self.cells()], ["a1", "a2"])
        self.click(self.view.filter_bar.chips[1])
        self.choose("Remove this filter")
        for path in (("Status", "Ascending"), ("Name", "Descending")):
            self.click(self.view.sort_button)
            self.choose(*path)
        self.assertEqual([row[0] for row in self.cells()], ["a2", "a1", "a3"])
        self.assertEqual(self.chips(), ["↑ Status", "↓ Name", "Name contains a"])
        self.click(self.view.filter_bar.chips[1])
        self.choose("Ascending")
        self.assertEqual([row[0] for row in self.cells()], ["a1", "a2", "a3"])
        self.click(self.view.filter_bar.chips[0])
        self.choose("Remove this sort")
        self.assertEqual(self.chips(), ["↑ Name", "Name contains a"])
        self.check_screen()

    def test_multi_select(self):
        self.open("a", "b")
        self.click(self.view.property_button)
        self.answers = ["Tags", "red, blue"]
        self.choose("Multi-select")
        for option in ("blue", "red"):
            self.edit(0, 3, option)
        self.assertEqual(self.cells()[0][3], "red\nblue")
        self.edit(0, 3, "blue")  # the second click removes it
        self.assertEqual(self.cells()[0][3], "red")
        self.view.choose_value(1, 3)
        self.answers = ["green"]
        self.choose("New option…")
        self.assertEqual(
            (self.cells()[1][3], self.database().properties[2].options),
            ("green", ["red", "blue", "green"]),
        )
        self.click(self.view.filter_button)
        self.choose("Tags", "contains", "green")
        self.assertEqual([row[0] for row in self.cells()], ["b"])
        self.check_screen()
        self.choose_view("list")
        self.assertEqual(self.view.lists[0][0].cards[0][1], [("green", "green_back")])

    def test_option_cell_opens_menu(self):
        self.open("a")
        grid, calls = self.view.grid, []
        grid.on_choose = lambda r, c: calls.append((r, c))
        cell = grid.CellToRect(0, 1)
        self.mouse(grid.GetGridWindow(), wx.wxEVT_LEFT_DOWN, wx.Point(cell.x + 5, cell.y + 5))
        grid.SetGridCursor(0, 1)
        event = wx.KeyEvent(wx.wxEVT_KEY_DOWN)
        event.SetKeyCode(wx.WXK_RETURN)
        self.send(grid, event)
        self.assertEqual(calls, [(0, 1), (0, 1)])

    def test_checkbox_filter_and_hidden_new_row(self):
        self.open("a")
        self.click(self.view.property_button)
        self.answers = ["OK"]
        self.choose("Checkbox")
        self.click(self.view.filter_button)
        self.choose("OK", "checked")
        self.assertEqual(self.cells(), [])
        self.click(self.view.new_button)
        self.assertEqual(len(self.errors), 1)
        self.click(self.view.filter_bar.chips[0])  # clicking a chip changes the existing filter
        self.choose("unchecked")
        self.assertEqual(len(self.cells()), 2)
        self.check_screen()

    def test_cancelled_dialogs(self):
        self.open("a")
        before = self.database()
        self.click(self.view.property_button)
        for answers, name in (([None], "Text"), (["  "], "Text"), (["x", None], "Select")):
            self.answers = answers
            self.choose(name)
        self.header(1)
        for path in (("Rename",), ("Edit options",), ("Rename option", "Done")):
            self.answers = [None]
            self.choose(*path)
        self.yes = False
        self.choose("Delete property")
        self.label(wx.grid.wxEVT_GRID_CELL_RIGHT_CLICK, 0, 0)
        self.choose("Delete")
        self.assertEqual((self.database(), len(self.cells()), self.changes), (before, 1, 0))

    def test_header_menu(self):
        self.open("a")
        self.edit(0, 1, "Done")
        self.header(1)
        self.answers = ["Stage"]
        self.choose("Rename")
        self.assertEqual(self.view.grid.GetColLabelValue(1), "Stage")
        self.header(1)
        self.answers = ["Completed"]
        self.choose("Rename option", "Done")
        self.assertEqual(self.cells()[0][1], "Completed")
        self.header(1)
        self.answers = ["a,b"]
        self.choose("Rename option", "Completed")
        self.assertEqual(len(self.errors), 1)
        self.header(1)
        self.answers = [" x, y ,x,"]
        self.choose("Edit options")
        self.assertEqual(self.database().properties[0].options, ["x", "y"])
        self.assertEqual(self.cells()[0][1], "Completed")  # a deleted option is not lost
        self.edit(0, 1, "y")
        self.check_screen()
        self.header(1)
        self.choose("Group board by this")
        self.assertEqual(self.database().group, 1)
        self.header(1)
        self.choose("Delete property")
        self.assertEqual([p.name for p in self.database().properties], ["Date"])
        self.check_screen()
        self.menu = []
        self.header(0)
        self.assertEqual(self.menu, [])

    def test_open_button_and_row_menu(self):
        (row,) = self.open("a")
        grid = self.view.grid
        button = open_button(grid.CellToRect(0, 0))
        self.mouse(grid.GetGridWindow(), wx.wxEVT_MOTION, wx.Point(5, 5))
        self.assertEqual(grid.hovered, 0)
        self.mouse(grid.GetGridWindow(), wx.wxEVT_LEFT_DOWN, button.GetPosition() + wx.Point(5, 5))
        self.label(wx.grid.wxEVT_GRID_CELL_RIGHT_CLICK, 0, 0)
        self.choose("Open")
        self.assertEqual(self.opened, [row, row])
        self.choose("Delete")
        self.assertEqual((self.cells(), self.changes), ([], 1))
        self.check_screen()

    def test_theme(self):
        self.open("a", view="board")
        for theme in (DARK, LIGHT):
            self.view.set_theme(theme)
            self.assertEqual(self.view.GetBackgroundColour(), wx.Colour(theme["back"]))
            self.assertEqual(self.view.grid.GetDefaultCellTextColour(), wx.Colour(theme["text"]))
            self.assertEqual(self.view.lists[0][0].GetBackgroundColour(), wx.Colour(theme["back"]))

    def test_split_options(self):
        self.assertEqual(split_options(" , a,b , a"), ["a", "b"])


class LockedFileTest(ViewCase):
    """Nothing the user typed may be lost while the notes file cannot be written."""

    def locked(self, target, name):
        return patch.object(target, name, side_effect=StoreError("locked"))

    def test_cell_is_kept_and_saved_later(self):
        [row] = self.open("a")
        self.view.database.add_property("Note", "text")
        self.view.save()
        self.run_later()
        with self.locked(self.view.data, "set_value"):
            self.edit(0, 3, "important")
            self.view.refresh()
            self.assertEqual(self.view.grid.GetCellValue(0, 3), "important")
            self.assertEqual(len(self.errors), 1)
            self.assertTrue(self.view.timer.IsRunning())
            self.assertFalse(self.view.commit())
        self.view.on_retry(None)
        self.run_later()
        self.assertEqual(self.view.data.rows(self.page)[0].value(3), "important")
        self.assertFalse(self.view.timer.IsRunning())
        self.assertTrue(self.view.commit())
        self.check_screen()

    def test_title_is_kept_and_saved_later(self):
        self.open("old")
        with self.locked(self.store, "rename_page"):
            self.edit(0, 0, "new")
            self.assertEqual((self.view.grid.GetCellValue(0, 0), self.changes), ("new", 0))
        self.assertTrue(self.view.commit())
        self.run_later()
        self.assertEqual(([r.title for r in self.view.rows], self.changes), (["new"], 1))

    def test_other_changes_report_the_error(self):
        self.open("a")
        with self.locked(self.view.data, "save"):
            self.choose_view("board")
        self.assertEqual(self.view.database.view, "table")  # as it is in the file
        with self.locked(self.view.data, "add_rows"):
            self.view.new_row()
        with self.locked(self.store, "trash_page"):
            self.view.delete_row(self.view.rows[0])
        self.run_later()
        self.assertEqual((len(self.errors), self.changes), (3, 0))
        self.check_screen()


class ListBoardTest(ViewCase):
    def test_list(self):
        first, second = self.open("a", "")
        self.choose_view("list")
        self.assertEqual(self.database().view, "list")
        self.check_screen()
        box = self.view.lists[0][0]
        box.SetSelection(1)
        self.send(box, wx.CommandEvent(wx.wxEVT_LISTBOX_DCLICK, box.GetId()))
        key = wx.KeyEvent(wx.wxEVT_KEY_DOWN)
        key.SetKeyCode(wx.WXK_RETURN)
        box.SetSelection(0)
        self.send(box, key)
        self.assertEqual(self.opened, [second, first])
        self.context(box, 0)
        self.assertNotIn("Move to", test_menu.labels(self.menu))
        self.choose("Delete")
        self.assertEqual(self.cards(), [[UNTITLED]])
        self.check_screen()

    def test_empty_list_and_board(self):
        self.open(view="list")
        self.assertEqual(self.cards(), [[]])
        self.choose_view("board")
        self.assertEqual(self.cards(), [[], [], [], []])
        self.check_screen()

    def test_board_move_and_click(self):
        row, other = self.open("a", "b", view="board")
        self.check_screen()
        self.drag(3, 0, 0)
        self.assertEqual(self.cards(), [["a"], [], [], ["b"]])
        self.check_screen()
        self.drag(0, 0, 2)
        self.assertEqual(self.cards(), [[], [], ["a"], ["b"]])
        self.drag(2, 0, 3)
        self.assertEqual(self.cards(), [[], [], [], ["a", "b"]])
        self.assertEqual(self.opened, [])
        self.drag(3, 1, 3)
        self.assertEqual(self.opened, [other])
        self.context(self.view.lists[3][0], 0)
        self.choose("Move to", "In progress")
        self.assertEqual(self.cards(), [[], ["a"], [], ["b"]])
        self.context(self.view.lists[1][0], 0)
        self.choose("Move to", "No Status")
        self.assertEqual(self.view.data.rows(self.page)[0].values, {})
        self.check_screen()

    def test_card_values_and_tags(self):
        self.open("a", "")
        self.edit(0, 1, "Done")
        self.edit(0, 2, "31.12.2026")
        self.choose_view("list")
        self.assertEqual(
            self.view.lists[0][0].cards,
            [
                ("a", [("Done", "green_back"), ("31 December 2026", "")], "page"),
                (UNTITLED, [], "page"),
            ],
        )
        self.choose_view("board")
        # The value of the column is not repeated
        self.assertEqual(self.view.lists[2][0].cards, [("a", [("31 December 2026", "")], "page")])
        status = self.database().properties[0]
        self.assertEqual(
            [tag_color(status, value) for value in ("To do", "Done", "deleted")],
            ["red_back", "green_back", "gray_back"],
        )

    def test_narrow_window_hides_tab_names(self):
        self.open("a")
        names = [name for name, view in VIEW_NAMES]
        self.assertEqual([tab.GetLabel() for tab in self.view.tabs], names)
        self.frame.SetSize((420, 500))
        self.assertEqual([tab.GetLabel() for tab in self.view.tabs], ["Table", "", "", "", ""])
        self.assertLess(self.view.new_button.GetRect().right, self.view.GetClientSize().width)
        self.frame.SetSize((800, 500))
        self.assertEqual([tab.GetLabel() for tab in self.view.tabs], names)

    def test_columns_fit_window(self):
        self.open("a")
        grid = self.view.grid
        for width in (620, 800, 1600):
            self.frame.SetSize((width, 500))
            self.frame.Layout()
            total = sum(grid.GetColSize(c) for c in range(grid.GetNumberCols()))
            # Space is left for the "+" button on the right
            self.assertLess(total, grid.GetClientSize().width)
            self.assertEqual(self.view.property_button.GetPosition().x, total + 6)
            self.assertEqual(grid.add_row.GetPosition().y, 34 + 4)

    def test_new_row_under_column(self):
        self.open("a", view="board")
        box = self.view.lists[1][0]  # In progress
        self.mouse(box, wx.wxEVT_LEFT_DOWN, wx.Point(5, 10))
        self.assertEqual(self.cards(), [[], [UNTITLED], [], ["a"]])
        self.assertFalse(self.view.lists[1][0].HasCapture())
        self.check_screen()
        self.choose_view("list")
        box = self.view.lists[0][0]
        box.SetSelection(2)
        key = wx.KeyEvent(wx.wxEVT_KEY_DOWN)
        key.SetKeyCode(wx.WXK_RETURN)
        self.send(box, key)
        self.assertEqual(self.cards(), [["a", UNTITLED, UNTITLED]])
        self.context(self.view.lists[0][0], 3)  # the "+ New page" row has no menu
        self.assertEqual(self.menu, [])
        self.choose_view("table")
        self.click(self.view.grid.add_row)
        self.assertEqual(len(self.cells()), 4)

    def test_flat_button_click(self):
        self.open("a")
        tab = self.view.tabs[1]
        # A click pressed elsewhere and released here does not count
        self.mouse(tab, wx.wxEVT_LEFT_UP, wx.Point(5, 5))
        self.assertEqual(self.database().view, "table")
        self.mouse(tab, wx.wxEVT_LEFT_DOWN, wx.Point(5, 5))
        self.mouse(tab, wx.wxEVT_LEFT_UP, wx.Point(5, 5))
        self.assertEqual(self.database().view, "board")

    def test_settings_menu(self):
        self.open("a", view="board")
        self.click(self.view.more_button)
        self.answers = ["Kind", "x, y"]
        self.choose("Add property", "Select")
        self.click(self.view.more_button)
        self.choose("Group board by", "Kind")
        self.assertEqual([option for box, rows, option in self.view.lists], ["x", "y", ""])

    def test_drag_highlights_target(self):
        self.open("a", view="board")
        box, target = self.view.lists[3][0], self.view.lists[0][0]
        self.mouse(box, wx.wxEVT_LEFT_DOWN, self.point(box, 0))
        self.mouse(box, wx.wxEVT_MOTION, box.ScreenToClient(target.ClientToScreen((5, 5))))
        self.assertEqual(target.GetBackgroundColour(), wx.Colour(DARK["drop"]))
        self.send(box, wx.MouseCaptureLostEvent(box.GetId()))
        self.assertEqual(target.GetBackgroundColour(), wx.Colour(DARK["back"]))
        box.ReleaseMouse()

    def test_lost_mouse_cancels_drag(self):
        self.open("a", view="board")
        box = self.view.lists[3][0]
        self.mouse(box, wx.wxEVT_LEFT_DOWN, self.point(box, 0))
        self.assertTrue(box.HasCapture())
        self.send(box, wx.MouseCaptureLostEvent(box.GetId()))
        self.mouse(box, wx.wxEVT_LEFT_UP, self.point(box, 0))
        self.assertFalse(box.HasCapture())
        self.assertEqual(self.opened, [])

    def test_board_without_select(self):
        self.open("a", view="board")
        database = self.database()
        self.view.data.remove_property(self.page, database, 1)
        self.view.show(self.page)
        self.check_screen()
        self.assertTrue(self.view.message.IsShown())


class CalendarGalleryTest(ViewCase):
    def open_month(self, *titles):
        ids = self.open(*titles, view="calendar")
        self.view.calendar.go(date(2027, 1, 15))
        return ids

    def place(self, day):
        weeks = self.view.calendar.weeks
        return next((w, d) for w, week in enumerate(weeks) for d in range(7) if week[d][0] == day)

    def middle(self, day):
        cell = self.view.calendar.cell(*self.place(day))
        return wx.Point(cell.x + cell.width // 2, cell.y + cell.height - 5)

    def test_months(self):
        self.open_month("a")
        calendar = self.view.calendar
        calendar.step(-1)
        self.assertEqual(calendar.month, date(2026, 12, 1))
        calendar.step(13)
        self.assertEqual(calendar.month, date(2028, 1, 1))
        self.click(calendar.today)
        self.assertEqual(calendar.month, date.today().replace(day=1))
        self.check_screen()

    def test_new_open_and_drag(self):
        self.open_month()
        calendar = self.view.calendar
        day, other = date(2027, 1, 5), date(2027, 1, 20)
        self.mouse(
            calendar,
            wx.wxEVT_LEFT_DOWN,
            calendar.add_box(*self.place(day)).GetPosition() + wx.Point(5, 5),
        )
        (row,) = self.view.rows
        self.assertEqual(row.values, {2: "2027-01-05"})
        point = calendar.cards(*self.place(day))[0][0].GetPosition() + wx.Point(5, 5)
        self.mouse(calendar, wx.wxEVT_LEFT_DOWN, point)
        self.mouse(calendar, wx.wxEVT_LEFT_UP, point)
        self.assertEqual(self.opened, [row.id])
        self.mouse(calendar, wx.wxEVT_LEFT_DOWN, point)
        calendar.dragging = True
        self.mouse(calendar, wx.wxEVT_LEFT_UP, self.middle(other))
        self.assertEqual(self.view.rows[0].values, {2: "2027-01-20"})
        self.assertEqual(self.opened, [row.id])
        self.check_screen()
        self.mouse(
            calendar,
            wx.wxEVT_RIGHT_UP,
            calendar.cards(*self.place(other))[0][0].GetPosition() + wx.Point(5, 5),
        )
        self.choose("Delete")
        self.assertEqual(self.view.rows, [])

    def test_crowded_day(self):
        ids = self.open_month(*"abcdefghijkl")
        for page_id in ids:
            self.view.data.set_value(self.page, page_id, 2, "2027-01-05")
        self.view.refresh()
        cards = self.view.calendar.cards(*self.place(date(2027, 1, 5)))
        self.assertEqual(len(cards) - 1 + cards[-1][1], 12)
        self.assertIsNone(self.view.calendar.row_at(cards[-1][0].GetPosition() + wx.Point(3, 3)))

    def test_without_date(self):
        self.open("a", view="calendar")
        self.view.delete_property(self.view.database.properties[1])
        self.run_later()
        self.assertIn("Date", self.view.message.GetLabel())
        self.check_screen()

    def test_gallery(self):
        first, second = self.open("a", "b", view="gallery")
        gallery = self.view.gallery
        self.check_screen()
        self.mouse(gallery, wx.wxEVT_LEFT_UP, gallery.card_rect(1).GetPosition() + wx.Point(5, 5))
        self.assertEqual(self.opened, [second])
        # "New page"
        self.mouse(gallery, wx.wxEVT_LEFT_UP, gallery.card_rect(2).GetPosition() + wx.Point(5, 5))
        self.assertEqual(len(self.view.rows), 3)
        for key in (wx.WXK_RIGHT, wx.WXK_RETURN):
            event = wx.KeyEvent(wx.wxEVT_KEY_DOWN)
            event.SetKeyCode(key)
            self.send(gallery, event)
        self.assertEqual(self.opened, [second, first])
        self.check_screen()
        gallery.set_hovered(3)
        self.store.trash_page(first)
        self.view.refresh()
        self.send(gallery, event)  # the selected card is gone
        self.assertEqual(len(self.opened), 2)

    def test_covers_are_read_once(self):
        first, second = self.open("a", "b", view="gallery")
        gallery, loads = self.view.gallery, []
        image = wx.Image(40, 40)
        with patch("ui.gallery.read_image", lambda data: image):
            gallery.fill(gallery.rows, gallery.cards, {}, {first: "x", second: "x"}, loads.append)
            for page_id in (first, second, first):
                self.assertEqual(gallery.cover(page_id, 100).GetWidth(), 100)
            self.assertIsNone(gallery.cover(99, 100))
        self.assertEqual(loads, ["x"])


class RandomTest(ViewCase):
    def test_random_operations(self):
        random.seed(7)
        self.open()
        for step in range(250):
            database, rows = self.expected()
            operations = ["new", "view", "sort", "filter", "property"]
            if database.view == "table":
                operations += ["header"] * 2 + (["edit"] * 5 if rows else [])
            elif rows and database.view in ("list", "board"):
                operations += ["delete"] + (
                    ["move"] * 4 if database.view == "board" and database.group_property() else []
                )
            operation = random.choice(operations)
            with self.subTest(step=step, operation=operation):
                self.act(operation, database, rows)
                self.check_screen()

    def act(self, operation, database, rows):
        columns = [database.property(TITLE)] + database.properties
        if operation == "new":
            self.click(self.view.new_button)
        elif operation == "view":
            self.choose_view(random.choice(VIEW_NAMES)[1])
        elif operation == "sort":
            self.click(self.view.sort_button)
            path = random.choice(
                [(random.choice(columns).name, "Ascending"), ("Name", "Descending")]
                + [("Remove sorts",)] * bool(database.sorts)
            )
            self.choose(*path)
        elif operation == "filter":
            self.click(self.view.filter_button)
            self.answers = [random.choice(["a", "I", "1"])]
            self.choose(
                *random.choice(
                    [("Name", "contains")] + [("Remove filters",)] * 2 * bool(database.filters)
                )
            )
        elif operation == "property":
            self.click(self.view.property_button)
            self.answers = [f"p{random.randrange(999)}", "Open, Closed"]
            self.choose(random.choice(TYPE_NAMES)[0])
        elif operation == "edit":
            r, c = random.randrange(len(rows)), random.randrange(len(columns))
            prop, stored = columns[c], rows[r].value(columns[c].id)
            values = {
                "text": ["", "ışık", "İz", "abc"],
                "number": ["", "3,5", "10", "x"],
                "date": ["", "31.12.2026", "2025-01-02"],
                "checkbox": ["", "1"],
                "select": [""] + prop.options,
                "multi_select": [""] + prop.options,
            }[prop.type]
            self.edit(r, c, random.choice(values or [stored]))
        elif operation == "header" and len(columns) > 1:
            c = random.randrange(1, len(columns))
            self.header(c)
            choices = ["Rename", "Delete property"]
            if columns[c].type == "select":
                choices += ["Group board by this"]
            if columns[c].type in ("select", "multi_select"):
                choices += ["Edit options"]
                choices += ["Rename option"] if columns[c].options else []
            choice = random.choice(choices)
            self.answers = [random.choice(["Open", "New, Done", "q"])]
            if choice == "Rename option":
                self.answers = [f"o{random.randrange(99)}"]
                self.choose(choice, random.choice(columns[c].options))
            else:
                self.choose(choice)
        else:
            i = random.choice([i for i, (box, r, o) in enumerate(self.view.lists) if r])
            box = self.view.lists[i][0]
            if operation == "move":
                self.drag(i, 0, random.randrange(len(self.view.lists)))
            elif operation == "delete":
                self.context(box, random.randrange(len(box.cards)))
                self.choose("Delete")


if __name__ == "__main__":
    unittest.main()
