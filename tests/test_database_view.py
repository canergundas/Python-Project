"""Veritabanı görünümünü ekran dışındaki gerçek bir pencerede, olay göndererek sınar."""
import random
import sqlite3
import unittest
from unittest.mock import patch

import wx
import wx.grid

from core.database import TITLE, Database, show_value
from tests.test_database import PAGE
from ui.database_view import TYPE_NAMES, UNTITLED, VIEW_NAMES, DatabaseView, split_options
from ui.table import open_button, tag_color
from ui.theme import DARK, LIGHT

app = wx.GetApp() or wx.App()


class FakeStore:
    """core/store.py'nin görünümün kullandığı kadarı."""

    def __init__(self):
        self.db = sqlite3.connect(":memory:")
        self.db.execute("PRAGMA foreign_keys = ON")
        self.db.execute(PAGE)

    def add_page(self, parent_id, title):
        with self.db:
            return self.db.execute("INSERT INTO page (parent_id, title, pos) SELECT ?, ?, COUNT(*) FROM page",
                                   (parent_id, title)).lastrowid

    def rename_page(self, page_id, title):
        with self.db:
            self.db.execute("UPDATE page SET title = ? WHERE id = ?", (title, page_id))

    def trash_page(self, page_id):
        with self.db:
            self.db.execute("UPDATE page SET deleted = 1 WHERE id = ?", (page_id,))


class ViewCase(unittest.TestCase):
    def setUp(self):
        self.store = FakeStore()
        self.addCleanup(self.store.db.close)
        self.page = self.store.add_page(None, "Veritabanı")
        self.opened, self.changes, self.errors, self.menu = [], 0, [], []
        self.answers, self.yes = [], True
        self.frame = wx.Frame(None, size=(800, 500), pos=(-3000, 0))
        self.addCleanup(self.frame.Destroy)
        self.view = DatabaseView(self.frame, self.store, self.opened.append, self.count_change)
        self.view.ask_text = lambda title, value="": self.answers.pop(0)
        self.view.confirm = lambda message: self.yes
        self.view.show_error = self.errors.append
        self.view.popup = lambda items: setattr(self, "menu", items)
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

    # --- Kullanıcı gibi davranma ---

    def run_later(self):
        app.ProcessPendingEvents()

    def click(self, button):
        event = wx.CommandEvent(wx.wxEVT_BUTTON, button.GetId())
        event.SetEventObject(button)
        button.GetEventHandler().ProcessEvent(event)
        self.run_later()

    def choose(self, *labels):
        """Son açılan menüden alt menüleri izleyerek seçer."""
        items = self.menu
        for label in labels:
            items = dict(items)[label]
        items()
        self.run_later()

    def choose_view(self, view):
        self.click(self.view.tabs[[v for name, v in VIEW_NAMES].index(view)])

    def edit(self, r, c, value):
        """Hücrenin kendi düzenleyicisini açıp değeri yazar."""
        grid = self.view.grid
        grid.SetGridCursor(r, c)
        grid.EnableCellEditControl()
        editor = grid.GetCellEditor(r, c)
        control = editor.GetControl()
        if isinstance(control, wx.Choice):
            self.assertTrue(control.SetStringSelection(value))
        elif isinstance(control, wx.CheckBox):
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
        """i'nci satırın ortası (kutunun kendi koordinatında)."""
        height = next(y for y in range(200) if box.row_at((5, y)) == 0)
        step = next((y for y in range(height, 200) if box.row_at((5, y)) == 1), height + 16) - height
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

    # --- Denetim ---

    def database(self):
        return self.view.data.load(self.page)

    def expected(self):
        database = self.database()
        return database, database.visible_rows(self.view.data.rows(self.page))

    def cells(self):
        grid = self.view.grid
        return [[grid.GetCellValue(r, c) for c in range(grid.GetNumberCols())] for r in range(grid.GetNumberRows())]

    def cards(self):
        return [[title for title, values in box.cards] for box, r, o in self.view.lists]

    def check_screen(self):
        """Ekran, saklanan verinin tam karşılığı olmalı."""
        database, rows = self.expected()
        self.assertEqual(self.view.database, database)
        self.assertEqual([v for tab, (name, v) in zip(self.view.tabs, VIEW_NAMES) if tab.active], [database.view])
        self.assertEqual((self.view.sort_chip.IsShown(), self.view.filter_chip.IsShown()),
                         (bool(database.sort and database.property(database.sort[0])),
                          bool(database.filter and database.property(database.filter[0]))))
        self.assertEqual(self.view.grid.IsShown(), database.view == "table")
        self.assertEqual(self.view.board.IsShown(), database.view != "table")
        if database.view == "table":
            columns = [database.property(TITLE)] + database.properties
            self.assertEqual(self.cells(), [
                [row.value(p.id) if p.type in ("checkbox", "text") or p.id == TITLE else show_value(p, row.value(p.id))
                 for p in columns] for row in rows])
            self.assertEqual([self.view.grid.GetColLabelValue(c) for c in range(len(columns))],
                             [p.name for p in columns])
        elif database.view == "list":
            self.assertEqual(self.cards(), [[row.title or UNTITLED for row in rows]])
        elif database.group_property():
            groups = database.groups(rows)
            self.assertEqual([option for b, r, option in self.view.lists], [option for option, r in groups])
            self.assertEqual(self.cards(), [[row.title or UNTITLED for row in r] for o, r in groups])
        else:
            self.assertEqual(self.view.lists, [])
            self.assertIn("Seçim", self.view.message.GetLabel())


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
        row, = self.open("a")
        for name, type in (("Sayı", "number"), ("Not", "text"), ("Tamam", "checkbox")):
            self.click(self.view.property_button)
            self.answers = [name]
            self.choose(dict((t, n) for n, t in TYPE_NAMES)[type])
        for c, value in ((0, "Yeni ad"), (1, "Bitti"), (2, "31.12.2026"), (3, "3,5"), (4, "İğne"), (5, "1")):
            self.edit(0, c, value)
            self.check_screen()
        self.assertEqual(self.view.data.rows(self.page)[0].values,
                         {1: "Bitti", 2: "2026-12-31", 3: "3.5", 4: "İğne", 5: "1"})
        self.assertEqual(self.cells(), [["Yeni ad", "Bitti", "31 Aralık 2026", "3,5", "İğne", "1"]])
        self.assertEqual(self.changes, 1)
        self.edit(0, 5, "")
        self.edit(0, 1, "")
        self.assertNotIn(5, self.view.data.rows(self.page)[0].values)
        self.check_screen()

    def test_invalid_input_keeps_old_value(self):
        self.open("a")
        self.edit(0, 2, "1.1.2026")
        self.edit(0, 2, "yarın")
        self.assertEqual(len(self.errors), 1)
        self.assertEqual(self.cells()[0][2], "1 Ocak 2026")
        self.check_screen()

    def test_open_edit_saved_on_page_change(self):
        self.open("a")
        self.view.grid.SetGridCursor(0, 0)
        self.view.grid.EnableCellEditControl()
        editor = self.view.grid.GetCellEditor(0, 0)
        editor.GetControl().SetValue("yarım")
        editor.DecRef()
        self.view.show(self.store.add_page(None, "başka"))
        self.run_later()
        self.assertEqual(self.view.data.rows(self.page)[0].title, "yarım")

    def test_sort_by_header(self):
        self.open("ş", "s", "z")
        for expected, mark in ((["s", "ş", "z"], "↑ Ad"), (["z", "ş", "s"], "↓ Ad"), (["ş", "s", "z"], "")):
            self.sort_click(0)
            self.assertEqual([row[0] for row in self.cells()], expected)
            self.assertEqual(self.view.sort_chip.GetLabel(), mark)
            self.check_screen()

    def test_sort_menu(self):
        self.open("b", "a")
        self.click(self.view.sort_button)
        self.choose("Ad", "Artan")
        self.assertEqual([row[0] for row in self.cells()], ["a", "b"])
        self.choose("Ad", "Azalan")
        self.assertEqual([row[0] for row in self.cells()], ["b", "a"])
        self.choose("Sıralamayı kaldır")
        self.assertIsNone(self.database().sort)
        self.check_screen()

    def test_filter_menu(self):
        self.open("Irmak", "elma")
        self.edit(0, 1, "Bitti")
        self.click(self.view.filter_button)
        self.answers = ["ırm"]
        self.choose("Ad", "içerir")
        self.assertEqual([row[0] for row in self.cells()], ["Irmak"])
        self.assertEqual(self.view.filter_chip.GetLabel(), "Ad içerir ırm")
        for path, titles in ((("Durum", "eşittir", "Bitti"), ["Irmak"]), (("Durum", "boş"), ["elma"]),
                             (("Durum", "boş değil"), ["Irmak"]), (("Filtreyi kaldır",), ["Irmak", "elma"])):
            self.choose(*path)
            self.assertEqual([row[0] for row in self.cells()], titles)
            self.check_screen()
        self.edit(0, 2, "1.6.2026")
        self.click(self.view.filter_button)
        for operator, text, count in (("küçüktür", "2.6.2026", 1), ("büyüktür", "2026-06-01", 0)):
            self.answers = [text]
            self.choose("Tarih", operator)
            self.assertEqual(len(self.cells()), count)
        before = self.database().filter
        for answer in ("bozuk", None, " "):
            self.answers = [answer]
            self.choose("Tarih", "eşittir")
        self.assertEqual((self.database().filter, len(self.errors)), (before, 1))

    def test_checkbox_filter_and_hidden_new_row(self):
        self.open("a")
        self.click(self.view.property_button)
        self.answers = ["Tamam"]
        self.choose("Onay kutusu")
        self.click(self.view.filter_button)
        self.choose("Tamam", "işaretli")
        self.assertEqual(self.cells(), [])
        self.click(self.view.new_button)
        self.assertEqual(len(self.errors), 1)
        self.choose("Tamam", "işaretsiz")
        self.assertEqual(len(self.cells()), 2)
        self.check_screen()

    def test_cancelled_dialogs(self):
        self.open("a")
        before = self.database()
        self.click(self.view.property_button)
        for answers, name in (([None], "Metin"), (["  "], "Metin"), (["x", None], "Seçim")):
            self.answers = answers
            self.choose(name)
        self.header(1)
        for path in (("Adını değiştir",), ("Seçenekleri düzenle",), ("Seçeneği yeniden adlandır", "Bitti")):
            self.answers = [None]
            self.choose(*path)
        self.yes = False
        self.choose("Özelliği sil")
        self.label(wx.grid.wxEVT_GRID_CELL_RIGHT_CLICK, 0, 0)
        self.choose("Sil")
        self.assertEqual((self.database(), len(self.cells()), self.changes), (before, 1, 0))

    def test_header_menu(self):
        self.open("a")
        self.edit(0, 1, "Bitti")
        self.header(1)
        self.answers = ["Aşama"]
        self.choose("Adını değiştir")
        self.assertEqual(self.view.grid.GetColLabelValue(1), "Aşama")
        self.header(1)
        self.answers = ["Tamamlandı"]
        self.choose("Seçeneği yeniden adlandır", "Bitti")
        self.assertEqual(self.cells()[0][1], "Tamamlandı")
        self.header(1)
        self.answers = ["a,b"]
        self.choose("Seçeneği yeniden adlandır", "Tamamlandı")
        self.assertEqual(len(self.errors), 1)
        self.header(1)
        self.answers = [" x, y ,x,"]
        self.choose("Seçenekleri düzenle")
        self.assertEqual(self.database().properties[0].options, ["x", "y"])
        self.assertEqual(self.cells()[0][1], "Tamamlandı")    # silinen seçenek kaybolmaz
        self.edit(0, 1, "y")
        self.check_screen()
        self.header(1)
        self.choose("Panoyu buna göre grupla")
        self.assertEqual(self.database().group, 1)
        self.header(1)
        self.choose("Özelliği sil")
        self.assertEqual([p.name for p in self.database().properties], ["Tarih"])
        self.check_screen()
        self.menu = []
        self.header(0)
        self.assertEqual(self.menu, [])

    def test_open_button_and_row_menu(self):
        row, = self.open("a")
        grid = self.view.grid
        button = open_button(grid.CellToRect(0, 0))
        self.mouse(grid.GetGridWindow(), wx.wxEVT_MOTION, wx.Point(5, 5))
        self.assertEqual(grid.hovered, 0)
        self.mouse(grid.GetGridWindow(), wx.wxEVT_LEFT_DOWN, button.GetPosition() + wx.Point(5, 5))
        self.label(wx.grid.wxEVT_GRID_CELL_RIGHT_CLICK, 0, 0)
        self.choose("Aç")
        self.assertEqual(self.opened, [row, row])
        self.choose("Sil")
        self.assertEqual((self.cells(), self.changes), ([], 1))
        self.check_screen()

    def test_theme(self):
        self.open("a", view="board")
        for theme in (DARK, LIGHT):
            self.view.set_theme(theme)
            self.assertEqual(self.view.GetBackgroundColour(), wx.Colour(theme["back"]))
            self.assertEqual(self.view.grid.GetDefaultCellTextColour(), wx.Colour(theme["text"]))
            self.assertEqual(self.view.lists[0][0].GetBackgroundColour(), wx.Colour(theme["back"]))

    def test_real_menu(self):
        picked = []

        def fake(menu):
            sub = menu.GetMenuItems()[1].GetSubMenu()
            menu.ProcessEvent(wx.CommandEvent(wx.wxEVT_MENU, sub.GetMenuItems()[0].GetId()))
            self.view.ProcessEvent(wx.CommandEvent(wx.wxEVT_MENU, sub.GetMenuItems()[0].GetId()))

        with patch.object(self.view, "PopupMenu", fake):
            DatabaseView.popup(self.view, [("a", lambda: picked.append(1)), ("b & c", [("d", lambda: picked.append(2))])])
        self.assertEqual(set(picked), {2})

    def test_split_options(self):
        self.assertEqual(split_options(" , a,b , a"), ["a", "b"])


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
        self.assertNotIn("Taşı", dict(self.menu))
        self.choose("Sil")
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
        self.choose("Taşı", "Sürüyor")
        self.assertEqual(self.cards(), [[], ["a"], [], ["b"]])
        self.context(self.view.lists[1][0], 0)
        self.choose("Taşı", "Durum yok")
        self.assertEqual(self.view.data.rows(self.page)[0].values, {})
        self.check_screen()

    def test_card_values_and_tags(self):
        self.open("a", "")
        self.edit(0, 1, "Bitti")
        self.edit(0, 2, "31.12.2026")
        self.choose_view("list")
        self.assertEqual(self.view.lists[0][0].cards, [("a", [("Bitti", "green_back"), ("31 Aralık 2026", "")]), (UNTITLED, [])])
        self.choose_view("board")
        self.assertEqual(self.view.lists[2][0].cards, [("a", [("31 Aralık 2026", "")])])    # sütunun değeri yinelenmez
        durum = self.database().properties[0]
        self.assertEqual([tag_color(durum, value) for value in ("Yapılacak", "Bitti", "silinmiş")],
                         ["red_back", "green_back", "gray_back"])

    def test_columns_fit_window(self):
        self.open("a")
        grid = self.view.grid
        for width in (620, 800, 1600):
            self.frame.SetSize((width, 500))
            self.frame.Layout()
            total = sum(grid.GetColSize(c) for c in range(grid.GetNumberCols()))
            self.assertLess(total, grid.GetClientSize().width)    # sağda "+" düğmesine yer kalır
            self.assertEqual(self.view.property_button.GetPosition().x, total + 6)
            self.assertEqual(grid.add_row.GetPosition().y, 34 + 4)

    def test_new_row_under_column(self):
        self.open("a", view="board")
        box = self.view.lists[1][0]    # Sürüyor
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
        self.context(self.view.lists[0][0], 3)    # "+ Yeni sayfa" satırının menüsü yok
        self.assertEqual(self.menu, [])
        self.choose_view("table")
        self.click(self.view.grid.add_row)
        self.assertEqual(len(self.cells()), 4)

    def test_flat_button_click(self):
        self.open("a")
        tab = self.view.tabs[1]
        self.mouse(tab, wx.wxEVT_LEFT_UP, wx.Point(5, 5))    # başka yerde basılıp burada bırakılan tıklama sayılmaz
        self.assertEqual(self.database().view, "table")
        self.mouse(tab, wx.wxEVT_LEFT_DOWN, wx.Point(5, 5))
        self.mouse(tab, wx.wxEVT_LEFT_UP, wx.Point(5, 5))
        self.assertEqual(self.database().view, "board")

    def test_settings_menu(self):
        self.open("a", view="board")
        self.click(self.view.more_button)
        self.answers = ["Tür", "x, y"]
        self.choose("Özellik ekle", "Seçim")
        self.click(self.view.more_button)
        self.choose("Panoyu grupla", "Tür")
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


class RandomTest(ViewCase):
    def test_random_operations(self):
        random.seed(7)
        self.open()
        for step in range(250):
            database, rows = self.expected()
            operations = ["new", "view", "sort", "filter", "property"]
            if database.view == "table":
                operations += ["header"] * 2 + (["edit"] * 5 if rows else [])
            elif rows:
                operations += ["delete"] + (["move"] * 4 if database.view == "board" and database.group_property() else [])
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
            path = random.choice([(random.choice(columns).name, "Artan"), ("Ad", "Azalan"), ("Sıralamayı kaldır",)])
            self.choose(*path)
        elif operation == "filter":
            self.click(self.view.filter_button)
            self.answers = [random.choice(["a", "I", "1"])]
            self.choose(*random.choice([("Ad", "içerir"), ("Filtreyi kaldır",), ("Filtreyi kaldır",)]))
        elif operation == "property":
            self.click(self.view.property_button)
            self.answers = [f"p{random.randrange(999)}", "Açık, Kapalı"]
            self.choose(random.choice(TYPE_NAMES)[0])
        elif operation == "edit":
            r, c = random.randrange(len(rows)), random.randrange(len(columns))
            property, stored = columns[c], rows[r].value(columns[c].id)
            values = {"text": ["", "ışık", "İz", "abc"], "number": ["", "3,5", "10", "x"],
                      "date": ["", "31.12.2026", "2025-01-02", "x"], "checkbox": ["", "1"],
                      "select": [""] + property.options}[property.type]
            self.edit(r, c, random.choice(values or [stored]))
        elif operation == "header" and len(columns) > 1:
            c = random.randrange(1, len(columns))
            self.header(c)
            choices = ["Adını değiştir", "Özelliği sil"]
            if columns[c].type == "select":
                choices += ["Seçenekleri düzenle", "Panoyu buna göre grupla"]
                choices += ["Seçeneği yeniden adlandır"] if columns[c].options else []
            choice = random.choice(choices)
            self.answers = [random.choice(["Açık", "Yeni, Bitti", "q"])]
            if choice == "Seçeneği yeniden adlandır":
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
                self.choose("Sil")


if __name__ == "__main__":
    unittest.main()
