"""The database page: table, board, calendar, list and gallery views."""

from contextlib import suppress

import wx
import wx.grid

from core.database import TITLE, DatabaseStore, parse_value, show_value
from core.store import StoreError
from ui.calendar_view import CalendarView
from ui.card_list import CardList, ColumnHeading
from ui.date_picker import pick_date
from ui.dialogs import ask, ask_text, show_error
from ui.filter_bar import FilterBar
from ui.gallery import Gallery
from ui.menu import show_menu
from ui.options import option_items
from ui.table import Table, tag_color
from ui.theme import GAP, THEME, color_scrollbar, px
from ui.widgets import FlatButton, ui_font

VIEW_NAMES = [
    ("Table", "table"),
    ("Board", "board"),
    ("Calendar", "calendar"),
    ("List", "list"),
    ("Gallery", "gallery"),
]
TYPE_NAMES = [
    ("Text", "text"),
    ("Number", "number"),
    ("Select", "select"),
    ("Multi-select", "multi_select"),
    ("Date", "date"),
    ("Checkbox", "checkbox"),
]
CHOICES = ("select", "multi_select")  # the types that have options
SIDE = px(24)  # space at the sides of the page
COLUMN_WIDTH = px(260)
UNTITLED = "Untitled"


class DatabaseView(wx.Panel):
    RETRY_MS = 2000

    def __init__(
        self, parent, store, on_open, on_change, page_icons=dict, images=None, locks=None
    ):
        """page_icons() returns the pages that have an icon, {id: emoji}.

        images: Images from core/images.py, for the gallery covers.
        locks: PasswordStore from core/password.py, to guard locked rows.
        """
        super().__init__(parent)
        self.store, self.on_open, self.on_change, self.page_icons = (
            store,
            on_open,
            on_change,
            page_icons,
        )
        self.images = images
        self.locks = locks
        self.data = DatabaseStore(store.db)
        self.theme = THEME
        self.page_id = None
        self.database = None
        self.rows = []  # the rows on the screen, in the order shown
        # (box, rows, option): one in the list view, one for each column in the board
        self.lists = []
        self.pressed = None  # the (box, position) pressed with the mouse in the board
        # Cells that could not be saved yet: {(row id, property id): stored text}
        self.unsaved = {}
        self.save_error = None  # why the last try failed
        self.timer = wx.Timer(self)
        self.Bind(wx.EVT_TIMER, self.on_retry, self.timer)

        self.toolbar = wx.BoxSizer(wx.HORIZONTAL)
        self.tabs = [
            self.button(name, view, lambda view=view: self.set_view(view), name)
            for name, view in VIEW_NAMES
        ]
        self.toolbar.AddStretchSpacer()
        self.filter_button = self.button("", "filter", self.open_filters, "Filter")
        self.sort_button = self.button("", "sort", self.open_sorts, "Sort")
        self.more_button = self.button("", "more", self.settings_menu, "View settings")
        self.new_button = self.button("New", "", self.new_row, kind="primary")
        self.buttons = self.tabs + [
            self.filter_button,
            self.sort_button,
            self.more_button,
            self.new_button,
        ]
        self.line = wx.Panel(self, size=(-1, 1))
        self.filter_bar = FilterBar(self)  # the active sorts and filters

        self.grid = Table(self, lambda r: self.open_row(self.rows[r].id), self.choose_value)
        self.property_button = self.grid.add_property
        self.property_button.Bind(wx.EVT_BUTTON, lambda e: self.property_menu())
        self.grid.add_row.Bind(wx.EVT_BUTTON, lambda e: self.new_row())
        self.grid.Bind(wx.grid.EVT_GRID_CELL_CHANGED, self.on_cell)
        self.grid.Bind(wx.grid.EVT_GRID_LABEL_LEFT_CLICK, self.on_label_click)
        self.grid.Bind(wx.grid.EVT_GRID_LABEL_RIGHT_CLICK, self.on_label_menu)
        self.grid.Bind(
            wx.grid.EVT_GRID_CELL_RIGHT_CLICK, lambda e: self.row_menu(self.rows[e.GetRow()])
        )
        # The list view is also built like a board, with one column
        self.board = wx.ScrolledWindow(self)
        self.board.SetScrollRate(20, 0)
        self.calendar = CalendarView(
            self, lambda row: self.open_row(row.id), self.new_row_on, self.set_day, self.row_menu
        )
        self.gallery = Gallery(self, self.open_row, self.new_row, self.row_menu)
        self.message = wx.StaticText(self)
        self.message.SetFont(ui_font())

        sizer = wx.BoxSizer(wx.VERTICAL)
        sizer.Add(self.toolbar, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.TOP, SIDE)
        sizer.AddSpacer(GAP)
        sizer.Add(self.line, 0, wx.EXPAND | wx.LEFT | wx.RIGHT, SIDE)
        sizer.AddSpacer(GAP)
        sizer.Add(self.filter_bar, 0, wx.EXPAND | wx.LEFT | wx.RIGHT, SIDE)
        sizer.Add(self.message, 0, wx.LEFT | wx.RIGHT, SIDE)
        sizer.Add(self.grid, 1, wx.EXPAND | wx.LEFT | wx.RIGHT, SIDE)
        for window in (self.board, self.calendar, self.gallery):
            sizer.Add(window, 1, wx.EXPAND | wx.LEFT | wx.RIGHT, SIDE)
        self.SetSizer(sizer)
        self.Bind(wx.EVT_SIZE, self.on_size)
        self.refresh()

    def button(self, label, icon, action, tip="", kind=""):
        button = FlatButton(self, label, icon, kind)
        button.SetToolTip(tip)
        button.Bind(wx.EVT_BUTTON, lambda e: action())
        self.toolbar.Add(button, 0, wx.RIGHT, px(4))
        return button

    # --- Dialogs that tests replace ---

    def ask_text(self, title, value=""):
        return ask_text(self, title, value)

    def confirm(self, message):
        return ask(self, message, "Delete")

    def show_error(self, message):
        show_error(self, message)

    def popup(self, items, point=None):
        show_menu(self, items, point)

    def pick_date(self, stored, on_pick, point):
        pick_date(self, stored, on_pick, point)

    # --- Showing ---

    def show(self, page_id):
        self.commit()  # a half-edited cell must be written to the old page
        self.page_id = page_id
        self.database = self.data.load(page_id)
        self.refresh()

    def commit(self):
        """Saves the cell being edited; must also be called before the window closes.

        Returns False if a cell could not be saved; its text stays in the table.
        """
        if self.grid.IsCellEditControlEnabled():
            self.grid.DisableCellEditControl()  # sends the event that calls on_cell
        elif self.unsaved and not self.save_cells():
            self.show_cell_error()
        return not self.unsaved

    def save_cells(self):
        """Saves the changed cells; those that fail are tried again until it works."""
        renamed = any(property_id == TITLE for _, property_id in self.unsaved)
        try:
            for (row_id, property_id), value in self.unsaved.items():
                if property_id == TITLE:
                    self.store.rename_page(row_id, value)
                else:
                    self.data.set_value(self.page_id, row_id, property_id, value)
        except StoreError as error:
            self.save_error = error
            self.timer.StartOnce(self.RETRY_MS)
            return False
        self.timer.Stop()
        self.unsaved.clear()
        if renamed:
            self.on_change()
        self.changed()
        return True

    def on_retry(self, event):
        self.save_cells()

    def show_cell_error(self):
        self.show_error(
            f"Could not save the cell ({self.save_error}).\n"
            "Your text is still in the table; saving will be tried again automatically."
        )

    def write(self, action, *values):
        """Performs a Store operation and refreshes; reports an error and returns False."""
        try:
            action(*values)
        except StoreError as error:
            self.write_failed(error)
            return False
        self.changed()
        return True

    def write_failed(self, error):
        self.show_error(f"The operation failed: {error}")
        with suppress(StoreError):  # the settings on the screen must match the file again
            self.database = self.data.load(self.page_id)
        self.changed()

    def changed(self):
        # Refreshing may delete the window that sent the event, so refresh after the event ends.
        wx.CallAfter(self.refresh)

    def save(self):
        return self.write(self.data.save, self.page_id, self.database)

    def is_locked_row(self, row_id):
        return self.locks is not None and self.locks.locked_ancestor(row_id) is not None

    def has_locked_row(self, row_id):
        return self.locks is not None and self.locks.has_locked_in_subtree(row_id)

    def locked_row_ids(self):
        return {row.id for row in self.rows if self.is_locked_row(row.id)}

    def row_icons(self, locked=None):
        locked = self.locked_row_ids() if locked is None else locked
        icons = dict(self.page_icons())
        for row_id in locked:
            icons[row_id] = "lock"
        return icons

    def refresh(self):
        if not self:  # the window may have closed before the waiting refresh
            return
        if self.grid.IsCellEditControlEnabled():
            self.grid.DisableCellEditControl()
        if self.unsaved:  # the table holds the only copy of these cells
            return
        database = self.database
        for button in self.buttons:
            button.Enable(database is not None)
        view = database.view if database else None
        self.rows = database.visible_rows(self.data.rows(self.page_id)) if database else []
        locked = self.locked_row_ids()
        icons = self.row_icons(locked)
        self.message.SetLabel("" if database else "This page is not a database.")
        if view == "board" and not database.group_property():
            self.message.SetLabel("Add a Select property to use the board.")
        if view == "calendar" and not database.date_property():
            self.message.SetLabel("Add a Date property to use the calendar.")
        self.message.Show(bool(self.message.GetLabel()))
        self.grid.Show(view == "table")
        self.board.Show(view in ("list", "board"))
        self.calendar.Show(view == "calendar" and database.date_property() is not None)
        self.gallery.Show(view == "gallery")
        self.lists = []
        self.board.DestroyChildren()
        for tab, (name, tab_view) in zip(self.tabs, VIEW_NAMES):
            tab.active = tab_view == view
        self.fit_tabs()
        self.filter_bar.fill(database)
        if view == "table":
            self.grid.fill(
                [database.property(TITLE)] + database.properties, self.rows, icons, locked
            )
        elif view == "list":
            self.board.SetSizer(wx.BoxSizer(wx.HORIZONTAL))
            self.add_list(self.rows, None, [self.card(row, icons=icons) for row in self.rows])
        elif view == "board":
            self.fill_board(icons)
        elif view == "calendar":
            self.calendar.fill(
                lambda year, month: self.database.month(self.rows, year, month), icons
            )
        elif view == "gallery":
            covers = (
                {
                    pid: img
                    for pid, img in self.images.covers(self.page_id).items()
                    if pid not in locked
                }
                if self.images
                else {}
            )
            previews = {
                pid: text
                for pid, text in self.data.previews(self.page_id).items()
                if pid not in locked
            }
            self.gallery.fill(
                self.rows,
                [self.card(row, icons=icons) for row in self.rows],
                previews,
                covers,
                self.images and self.images.load,
            )
        self.apply_theme()
        self.Layout()
        self.board.FitInside()

    def on_size(self, event):
        event.Skip()
        self.fit_tabs()

    def fit_tabs(self):
        """If the tabs do not fit, only the open one shows its name."""
        for tab, (name, view) in zip(self.tabs, VIEW_NAMES):
            tab.set_label(name)
        if self.toolbar.CalcMin().width > self.GetClientSize().width - 2 * SIDE:
            for tab in self.tabs:
                tab.set_label(tab.GetLabel() if tab.active else "")

    def card(self, row, skip=None, icons=None):
        """A list row or a board card: the title and the values that are not empty."""
        values = []
        for p in self.database.properties:
            value = row.value(p.id)
            if p.id != skip and value and p.type == "multi_select":
                values += [(option, tag_color(p, option)) for option in value.split("\n")]
            elif p.id != skip and value:
                text = "✓ " + p.name if p.type == "checkbox" else show_value(p, value)
                values.append((text, tag_color(p, value) if p.type == "select" else ""))
        icons = self.row_icons() if icons is None else icons
        return row.title or UNTITLED, values, icons.get(row.id) or "page"

    def fill_board(self, icons=None):
        self.board.SetSizer(wx.BoxSizer(wx.HORIZONTAL))
        group = self.database.group_property()
        if not group:
            return
        icons = self.row_icons() if icons is None else icons
        for option, rows in self.database.groups(self.rows):
            heading = ColumnHeading(
                self.board,
                option or f"No {group.name}",
                tag_color(group, option) if option else "back",
                len(rows),
            )
            self.add_list(rows, option, [self.card(row, group.id, icons) for row in rows], heading)

    def add_list(self, rows, option, cards, heading=None):
        """A column in the board (with heading), the whole page in the list view."""
        column = wx.BoxSizer(wx.VERTICAL)
        box = CardList(self.board, cards, flat=not heading, add=True)
        if heading:
            column.Add(heading, 0, wx.EXPAND | wx.BOTTOM, px(4))
            box.SetMinSize((COLUMN_WIDTH, -1))
            box.Bind(wx.EVT_MOTION, self.on_drag)
            box.Bind(wx.EVT_LEFT_UP, self.on_release)
            box.Bind(wx.EVT_MOUSE_CAPTURE_LOST, self.on_capture_lost)
        else:
            box.Bind(wx.EVT_LISTBOX_DCLICK, lambda e: self.open_selected(box))
        column.Add(box, 1, wx.EXPAND)
        self.board.GetSizer().Add(
            column, 0 if heading else 1, wx.EXPAND | wx.RIGHT, px(12) if heading else 0
        )
        box.Bind(wx.EVT_LEFT_DOWN, self.on_press)
        box.Bind(wx.EVT_KEY_DOWN, self.on_key)
        box.Bind(wx.EVT_CONTEXT_MENU, self.on_context)
        self.lists.append((box, rows, option))

    def set_theme(self, theme):
        self.theme = theme
        self.apply_theme()
        self.Refresh()

    def apply_theme(self):
        theme = self.theme
        for window in (self, self.board, self.message):
            window.SetBackgroundColour(theme["back"])
        self.message.SetForegroundColour(theme["faint"])
        self.line.SetBackgroundColour(theme["line"])
        for window in (
            self.buttons
            + self.filter_bar.chips
            + [self.grid, self.calendar, self.gallery]
            + list(self.board.GetChildren())
        ):
            window.set_theme(theme)
        color_scrollbar(self.board, theme)

    # --- Toolbar ---

    def set_view(self, view):
        self.commit()
        self.database.view = view
        self.save()

    def new_row(self, option=""):
        """option: in the board, the option of the column it was added from."""
        self.commit()
        self.add_row({self.database.group_property().id: option} if option else {})

    def new_row_on(self, day):
        """The "+" button of a day in the calendar."""
        self.add_row({self.database.date_property().id: day.isoformat()})

    def set_day(self, row, day):
        self.set_value(row.id, self.database.date_property().id, day.isoformat())

    def set_value(self, row_id, property_id, value):
        if self.is_locked_row(row_id):
            self.show_error("Unlock this page before editing it.")
            return
        self.write(self.data.set_value, self.page_id, row_id, property_id, value)

    def add_row(self, values):
        """values: {property id: stored text}."""
        try:
            [row_id] = self.data.add_rows(self.page_id, [("", values)])
        except StoreError as error:
            self.write_failed(error)
            return
        self.on_change()
        self.changed()
        if not any(
            row.id == row_id for row in self.database.visible_rows(self.data.rows(self.page_id))
        ):
            self.show_error("The new row is hidden because it does not match the filter.")

    def settings_menu(self):
        self.commit()
        items = [("Add property", self.type_items(), "add")]
        selects = [p for p in self.database.properties if p.type == "select"]
        if selects:
            items.append(
                (
                    "Group board by",
                    [(p.name, lambda p=p: self.set_group(p)) for p in selects],
                    "board",
                )
            )
        dates = [p for p in self.database.properties if p.type == "date"]
        if dates:
            items.append(
                (
                    "Calendar date",
                    [(p.name, lambda p=p: self.set_date(p)) for p in dates],
                    "calendar",
                )
            )
        self.popup(items)

    def open_filters(self):
        self.commit()
        self.filter_bar.filter_menu()

    def open_sorts(self):
        self.commit()
        self.filter_bar.sort_menu()

    def property_menu(self):
        self.commit()
        self.popup(self.type_items())

    def type_items(self):
        return [
            (name, lambda chosen=property_type: self.add_property(chosen), property_type)
            for name, property_type in TYPE_NAMES
        ]

    def add_property(self, property_type):
        name = (self.ask_text("Property name") or "").strip()
        if not name:
            return
        options = None
        if property_type in CHOICES:
            text = self.ask_text("Options (separated by commas)")
            if text is None:
                return
            options = split_options(text)
        self.database.add_property(name, property_type, options)
        self.save()

    # --- Property and row menus ---

    def header_menu(self, prop):
        items = [("Rename", lambda: self.rename_property(prop), "edit")]
        if prop.type in CHOICES:
            items.append(("Edit options", lambda: self.edit_options(prop), "list"))
            items.append(
                (
                    "Rename option",
                    [
                        (option, lambda o=option: self.rename_option(prop, o))
                        for option in prop.options
                    ],
                    "edit",
                )
            )
        if prop.type == "select":
            items.append(("Group board by this", lambda: self.set_group(prop), "board"))
        items += [None, ("Delete property", lambda: self.delete_property(prop), "trash")]
        self.popup(items)

    def rename_property(self, prop):
        name = (self.ask_text("Property name", prop.name) or "").strip()
        if name:
            prop.name = name
            self.save()

    def edit_options(self, prop):
        text = self.ask_text("Options (separated by commas)", ", ".join(prop.options))
        if text is not None:
            prop.options = split_options(text)
            self.save()

    def rename_option(self, prop, old):
        new = (self.ask_text("New name of the option", old) or "").strip()
        if "," in new:
            self.show_error("An option name cannot contain a comma.")
        elif new and new != old:
            self.write(self.data.rename_option, self.page_id, self.database, prop.id, old, new)

    def set_group(self, prop):
        self.database.group = prop.id
        self.save()

    def set_date(self, prop):
        self.database.date = prop.id
        self.save()

    def delete_property(self, prop):
        if self.confirm(f"Delete the property '{prop.name}' and all its values?"):
            self.write(self.data.remove_property, self.page_id, self.database, prop.id)

    def row_menu(self, row):
        self.commit()
        if self.is_locked_row(row.id):
            self.popup([("Unlock…", lambda: self.open_row(row.id), "unlock")])
            return
        items = [("Open", lambda: self.open_row(row.id), "page")]
        group = self.database.group_property()
        if self.database.view == "board" and group:
            items.append(
                (
                    "Move to",
                    [
                        (option or f"No {group.name}", lambda o=option: self.move(row.id, o))
                        for option in group.options + [""]
                    ],
                    "right",
                )
            )
        items += [None, ("Delete", lambda: self.delete_row(row), "trash")]
        self.popup(items)

    def open_row(self, row_id):
        wx.CallAfter(self.on_open, row_id)

    def delete_row(self, row):
        if self.has_locked_row(row.id):
            self.show_error("Unlock this page and its locked subpages before moving to trash.")
            return
        question = f"Delete '{row.title or UNTITLED}'?"
        if self.confirm(question) and self.write(self.store.trash_page, row.id):
            self.on_change()

    def move(self, row_id, option):
        self.set_value(row_id, self.database.group_property().id, option)

    # --- Table events ---

    def on_cell(self, event):
        r, c = event.GetRow(), event.GetCol()
        row, prop = self.rows[r], self.grid.columns[c]
        if self.is_locked_row(row.id):
            stored = row.value(prop.id)
            raw = prop.id == TITLE or prop.type in ("checkbox", "multi_select")
            self.grid.SetCellValue(r, c, stored if raw else show_value(prop, stored))
            self.show_error("Unlock this page before editing it.")
            return
        text = self.grid.GetCellValue(r, c)
        try:
            value = parse_value(prop, text)  # the title is a text property
        except ValueError as error:
            stored = row.value(prop.id)
            self.grid.SetCellValue(r, c, show_value(prop, stored))
            self.show_error(str(error))
            return
        self.unsaved[row.id, prop.id] = value
        if not self.save_cells():
            self.show_cell_error()

    def choose_value(self, r, c):
        """Opens the menu or picker of a select or date cell below the cell."""
        self.commit()
        row, prop = self.rows[r], self.grid.columns[c]
        if self.is_locked_row(row.id):
            self.show_error("Unlock this page before editing it.")
            return
        stored = row.value(prop.id)

        def on_set(value):
            self.set_value(row.id, prop.id, value)

        corner = self.grid.CalcScrolledPosition(self.grid.CellToRect(r, c).GetBottomLeft())
        point = self.grid.GetGridWindow().ClientToScreen(corner)
        if prop.type == "date":
            self.pick_date(stored, on_set, point)
        else:
            self.popup(option_items(self, prop, stored, on_set, self.save), point)

    def on_label_click(self, event):
        c = event.GetCol()
        if c < 0:
            event.Skip()
            return
        self.commit()
        property_id = self.grid.columns[c].id
        # ascending, descending, unsorted
        following = {((property_id, False),): [(property_id, True)], ((property_id, True),): []}
        self.filter_bar.set_sorts(
            following.get(tuple(self.database.sorts), [(property_id, False)])
        )

    def on_label_menu(self, event):
        if event.GetCol() > 0:  # the first column is the title and cannot be deleted
            self.commit()
            self.header_menu(self.grid.columns[event.GetCol()])

    # --- List and board events ---

    def list_of(self, box):
        """The (rows, option) of the box."""
        return next((rows, option) for other, rows, option in self.lists if other == box)

    def open_selected(self, box):
        rows, option = self.list_of(box)
        i = box.GetSelection()
        if i == len(rows):  # "+ New page"
            self.new_row(option)
        elif i != wx.NOT_FOUND:
            self.open_row(rows[i].id)

    def on_key(self, event):
        if event.GetKeyCode() in (wx.WXK_RETURN, wx.WXK_NUMPAD_ENTER):
            self.open_selected(event.GetEventObject())
        else:
            event.Skip()

    def on_context(self, event):
        box = event.GetEventObject()
        position = event.GetPosition()
        # The selected row is used when opened with the keyboard
        if position != wx.DefaultPosition:
            box.SetSelection(box.row_at(box.ScreenToClient(position)))
        rows, option = self.list_of(box)
        if 0 <= box.GetSelection() < len(rows):
            self.row_menu(rows[box.GetSelection()])

    def on_press(self, event):
        box = event.GetEventObject()
        rows, option = self.list_of(box)
        i = box.row_at(event.GetPosition())
        if i == len(rows):
            self.new_row(option)
            return
        event.Skip()
        if i != wx.NOT_FOUND and self.database.view == "board":
            self.pressed = (box, i)
            if not box.HasCapture():
                box.CaptureMouse()  # so that the release also arrives outside the box

    def on_drag(self, event):
        event.Skip()
        if self.pressed:
            target = self.list_at(event)
            for box, rows, option in self.lists:
                box.set_drop(box == target and box != self.pressed[0])

    def list_at(self, event):
        """The box of the column under the mouse, or None."""
        point = event.GetEventObject().ClientToScreen(event.GetPosition())
        return next(
            (box for box, rows, option in self.lists if box.GetScreenRect().Contains(point)), None
        )

    def end_drag(self):
        self.pressed = None
        for box, rows, option in self.lists:
            box.set_drop(False)

    def on_capture_lost(self, event):
        self.end_drag()

    def on_release(self, event):
        event.Skip()
        if event.GetEventObject().HasCapture():
            event.GetEventObject().ReleaseMouse()
        if not self.pressed:
            return
        source, i = self.pressed
        self.end_drag()
        target = self.list_at(event)
        row = self.list_of(source)[0][i]
        if target and target != source:
            self.move(row.id, self.list_of(target)[1])
        elif target and source.row_at(event.GetPosition()) == i:
            self.open_row(row.id)


def split_options(text):
    return list(dict.fromkeys(part.strip() for part in text.split(",") if part.strip()))
