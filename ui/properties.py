"""The properties below the title when a database row is open as a page.

Clicking a value changes it.
"""

import wx

from core.database import parse_value, show_value
from core.store import StoreError
from ui.date_picker import pick_date
from ui.dialogs import ask_text, show_error
from ui.menu import show_menu
from ui.options import option_items
from ui.table import draw_tags
from ui.theme import THEME, px
from ui.widgets import draw_check, draw_icon, draw_round, draw_text, ui_font

LINE = px(34)
NAMES = px(170)  # width of the property names
ENTER = (wx.WXK_RETURN, wx.WXK_NUMPAD_ENTER)


class PropertyPanel(wx.Panel):
    def __init__(self, parent, frame):
        """frame: the main window, with property_row() and database_view.data."""
        super().__init__(parent, style=wx.FULL_REPAINT_ON_RESIZE)
        self.frame = frame
        self.theme = THEME
        self.database_id = self.database = self.row = None
        self.hovered = -1
        self.editing = None  # the property being typed in the box
        self.SetBackgroundStyle(wx.BG_STYLE_PAINT)
        self.box = wx.TextCtrl(self, style=wx.BORDER_NONE | wx.TE_PROCESS_ENTER)
        self.box.SetFont(ui_font())
        self.box.Hide()
        self.box.Bind(wx.EVT_KEY_DOWN, self.on_box_key)
        self.box.Bind(wx.EVT_KILL_FOCUS, lambda event: (event.Skip(), self.commit()))
        self.Bind(wx.EVT_PAINT, self.on_paint)
        self.Bind(wx.EVT_MOTION, self.on_motion)
        self.Bind(wx.EVT_LEAVE_WINDOW, lambda event: self.set_hovered(-1))
        self.Bind(wx.EVT_LEFT_DOWN, lambda event: self.edit(self.hovered))

    # --- Dialogs that tests replace ---

    def ask_text(self, title, value=""):
        return ask_text(self, title, value)

    def show_error(self, message):
        show_error(self, message)

    def popup(self, items, point):
        show_menu(self, items, point)

    def pick_date(self, stored, on_pick, point):
        pick_date(self, stored, on_pick, point)

    # --- Showing ---

    def show(self):
        """Reads the properties of the open page; hides if the page is not a row of a database."""
        self.commit()
        found = self.frame.property_row()
        self.database_id, self.database, self.row = found or (None, None, None)
        self.Show(bool(found and self.database.properties))
        if self.IsShown():
            self.SetMinSize((-1, LINE * len(self.database.properties) + px(14)))
        self.Refresh()

    def set_theme(self, theme):
        self.theme = theme
        self.box.SetBackgroundColour(theme["hover"])
        self.box.SetForegroundColour(theme["text"])
        self.Refresh()

    def value_rect(self, n):
        return wx.Rect(NAMES, n * LINE, max(self.GetClientSize().width - NAMES, px(40)), LINE)

    # --- Changing ---

    def set_value(self, prop, stored):
        self.write("set_value", self.row.id, prop.id, stored)
        self.show()

    def save_database(self):
        return self.write("save", self.database)

    def write(self, name, *values):
        """Calls this DatabaseStore function; reports an error and returns False."""
        try:
            getattr(self.frame.database_view.data, name)(self.database_id, *values)
        except StoreError as error:
            # A dialog cannot open inside a focus event
            wx.CallAfter(self.show_error, f"Could not save the value: {error}")
            return False
        return True

    def edit(self, n):
        if n < 0 or not self.commit():
            return
        prop = self.database.properties[n]
        stored = self.row.value(prop.id)
        row = self.row

        def on_set(value):
            # Another page may have been opened while the menu was open
            if self.row and self.row.id == row.id:
                self.set_value(prop, value)

        point = self.ClientToScreen(self.value_rect(n).GetBottomLeft())
        if prop.type == "checkbox":
            on_set("" if stored else "1")
        elif prop.type == "date":
            self.pick_date(stored, on_set, point)
        elif prop.type in ("select", "multi_select"):
            self.popup(option_items(self, prop, stored, on_set, self.save_database), point)
        else:
            self.editing = prop
            rect = self.value_rect(n)
            height = self.box.GetCharHeight() + px(4)
            self.box.SetSize(
                rect.x + px(8), rect.y + (LINE - height) // 2, rect.width - px(16), height
            )
            self.box.ChangeValue(show_value(prop, stored))
            self.box.Show()
            self.box.SetFocus()
            self.box.SelectAll()

    def commit(self):
        """Stores the text in the box; if it is not valid, the old value stays.

        Returns False if it could not be saved; the box stays open with the text.
        """
        prop = self.editing
        if not prop:
            return True
        try:
            stored = parse_value(prop, self.box.GetValue())
        except ValueError as error:
            # A dialog cannot open inside a focus event
            wx.CallAfter(self.show_error, str(error))
            self.close_box()
            return True
        if not self.write("set_value", self.row.id, prop.id, stored):
            return False
        self.close_box()
        self.row.values[prop.id] = stored
        self.Refresh()
        return True

    def close_box(self):
        self.editing = None  # first, because hiding the box takes its focus and calls commit
        self.box.Hide()

    def on_box_key(self, event):
        if event.GetKeyCode() in ENTER:
            self.commit()
        elif event.GetKeyCode() == wx.WXK_ESCAPE:
            self.close_box()
        else:
            event.Skip()

    # --- Mouse and drawing ---

    def set_hovered(self, n):
        if n != self.hovered:
            self.hovered = n
            self.Refresh()

    def on_motion(self, event):
        n = event.GetPosition().y // LINE
        inside = 0 <= n < len(self.database.properties) and event.GetPosition().x >= NAMES
        self.set_hovered(n if inside else -1)
        self.SetCursor(wx.Cursor(wx.CURSOR_HAND if inside else wx.CURSOR_ARROW))

    def on_paint(self, event):
        theme = self.theme
        dc = wx.AutoBufferedPaintDC(self)
        dc.SetBackground(wx.Brush(theme["back"]))
        dc.Clear()
        if not self.database:
            return
        for n, prop in enumerate(self.database.properties):
            y = n * LINE
            draw_icon(dc, prop.type, wx.Rect(0, y, px(18), LINE), theme["faint"])
            dc.SetFont(ui_font())
            dc.SetTextForeground(theme["faint"])
            draw_text(dc, prop.name, wx.Rect(px(26), y, NAMES - px(34), LINE))
            rect = self.value_rect(n)
            if n == self.hovered or prop is self.editing:
                draw_round(
                    dc, wx.Rect(rect.x, y + 1, rect.width - 1, LINE - 3), px(5), theme["hover"]
                )
            self.draw_value(dc, prop, wx.Rect(rect.x + px(8), y, rect.width - px(16), LINE))
        dc.SetPen(wx.Pen(theme["line"]))
        y = self.GetClientSize().height - 1
        dc.DrawLine(0, y, self.GetClientSize().width, y)

    def draw_value(self, dc, prop, rect):
        stored = self.row.value(prop.id)
        dc.SetFont(ui_font())
        if prop.type == "checkbox":
            draw_check(dc, rect.x, rect.y + (LINE - px(16)) // 2, bool(stored), self.theme)
        elif not stored:
            dc.SetTextForeground(self.theme["faint"])
            draw_text(dc, "Empty", rect)
        elif prop.type in ("select", "multi_select"):
            draw_tags(dc, prop, stored, rect, self.theme)
        else:
            dc.SetTextForeground(self.theme["text"])
            draw_text(dc, show_value(prop, stored), rect)
