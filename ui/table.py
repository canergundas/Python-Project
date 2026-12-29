"""The table view of a database.

wx.grid.Grid does the editing, we draw everything that is visible.
"""

import wx
import wx.grid

from core.database import TITLE, show_value
from ui.theme import THEME, color_scrollbar, px
from ui.widgets import FlatButton, draw_check, draw_icon, draw_round, draw_tag, draw_text, ui_font

ROW_HEIGHT = px(34)
MARGIN = px(44)  # place of the "+" on the right and the "+ New page" button at the bottom
CHOSEN = ("select", "multi_select", "date")  # the types whose value is chosen in a popup
TAG_COLORS = (
    "red_back",
    "yellow_back",
    "green_back",
    "blue_back",
    "purple_back",
    "orange_back",
    "pink_back",
    "brown_back",
)


def tag_color(prop, value):
    """A color from the position of the option; a deleted option is gray."""
    if value not in prop.options:
        return "gray_back"
    return TAG_COLORS[prop.options.index(value) % len(TAG_COLORS)]


def draw_tags(dc, prop, stored, rect, theme):
    """The chosen options as tags side by side; the ones that do not fit are not visible."""
    for option in stored.split("\n"):
        used = draw_tag(dc, option, rect, theme[tag_color(prop, option)], theme["text"]) + px(5)
        rect = wx.Rect(rect.x + used, rect.y, rect.width - used, rect.height)
        if rect.width < px(24):
            break


def open_button(cell):
    """The place of the "Open" button at the right of the name cell."""
    return wx.Rect(cell.x + cell.width - px(44), cell.y + px(5), px(38), px(24))


class CellRenderer(wx.grid.GridCellRenderer):
    """Draws the cell according to the type of its property."""

    def __init__(self, prop):
        super().__init__()
        self.property = prop

    def Draw(self, grid, attr, dc, rect, row, col, selected):
        theme, property_type, value = grid.theme, self.property.type, grid.GetCellValue(row, col)
        dc.SetPen(wx.TRANSPARENT_PEN)
        dc.SetBrush(wx.Brush(theme["select" if selected else "back"]))
        dc.DrawRectangle(rect)
        inner = wx.Rect(rect.x + px(8), rect.y, rect.width - px(16), rect.height)
        dc.SetFont(ui_font())
        dc.SetTextForeground(theme["text"])
        if self.property.id == TITLE:
            self.draw_title(grid, dc, rect, inner, value, grid.icons[row], row == grid.hovered)
        elif property_type == "checkbox":
            draw_check(dc, inner.x, rect.y + (rect.height - px(16)) // 2, bool(value), theme)
        elif property_type in ("select", "multi_select") and value:
            draw_tags(dc, self.property, value, inner, theme)
        else:
            draw_text(
                dc, value, inner, wx.ALIGN_RIGHT if property_type == "number" else wx.ALIGN_LEFT
            )

    def draw_title(self, grid, dc, rect, inner, value, icon, hovered):
        theme = grid.theme
        draw_icon(dc, icon, wx.Rect(inner.x, inner.y, px(18), inner.height), theme["faint"])
        dc.SetFont(ui_font(weight=600))
        dc.SetTextForeground(theme["text"])
        draw_text(
            dc,
            value,
            wx.Rect(
                inner.x + px(24),
                inner.y,
                inner.width - px(24) - (px(40) if hovered else 0),
                inner.height,
            ),
        )
        if hovered:
            button = open_button(rect)
            draw_round(dc, button, px(4), theme["popup"], theme["line"])
            dc.SetFont(ui_font(9))
            dc.SetTextForeground(theme["soft"])
            dc.DrawLabel("Open", button, wx.ALIGN_CENTRE)

    def GetBestSize(self, grid, attr, dc, row, col):
        return dc.GetTextExtent(grid.GetCellValue(row, col)) + wx.Size(px(40), px(8))

    def Clone(self):
        return CellRenderer(self.property)


class Table(wx.grid.Grid):
    def __init__(self, parent, on_open, on_choose):
        super().__init__(parent, style=wx.WANTS_CHARS | wx.BORDER_NONE)
        self.on_open = on_open  # called with the position of the row
        self.on_choose = on_choose  # called with (row, column) in a select or date cell
        self.theme = THEME
        self.icons = []  # the page icon of each row
        self.columns = []  # the properties in the columns
        self.hovered = -1  # the row under the mouse
        self.CreateGrid(0, 0)
        self.SetRowLabelSize(0)
        self.SetColLabelSize(ROW_HEIGHT)
        self.SetDefaultRowSize(ROW_HEIGHT)
        self.SetDefaultCellFont(ui_font())
        self.SetMargins(MARGIN, MARGIN)
        self.DisableDragRowSize()
        wx.grid.GridCellBoolEditor.UseStringValues("1", "")
        header, body = self.GetGridColLabelWindow(), self.GetGridWindow()
        self.add_property = FlatButton(header, icon="add")
        self.add_row = FlatButton(body, "New page", "add")
        header.Bind(wx.EVT_PAINT, self.on_paint_header)
        body.Bind(wx.EVT_MOTION, self.on_motion)
        body.Bind(wx.EVT_LEAVE_WINDOW, lambda event: self.set_hovered(-1))
        body.Bind(wx.EVT_LEFT_DOWN, self.on_click)
        self.Bind(wx.EVT_SIZE, self.on_size)
        self.Bind(wx.EVT_KEY_DOWN, self.on_key)
        self.Bind(wx.grid.EVT_GRID_COL_SIZE, lambda event: self.place_buttons())

    def fill(self, columns, rows, page_icons, locked=()):
        cursor = self.GetGridCursorRow(), self.GetGridCursorCol()
        if self.GetNumberRows():
            self.DeleteRows(0, self.GetNumberRows())
        if self.GetNumberCols():
            self.DeleteCols(0, self.GetNumberCols())
        self.columns = columns
        self.icons = [page_icons.get(row.id) or "page" for row in rows]
        self.AppendCols(len(columns))
        self.AppendRows(len(rows))
        for c, prop in enumerate(columns):
            self.SetColLabelValue(c, prop.name)
            attr = wx.grid.GridCellAttr()
            attr.SetRenderer(CellRenderer(prop))
            if prop.type == "checkbox":
                attr.SetEditor(wx.grid.GridCellBoolEditor())
            self.SetColAttr(c, attr)
            if prop.type in CHOSEN:  # changed in a popup, not by typing
                attr.SetReadOnly()
            for r, row in enumerate(rows):
                stored = row.value(prop.id)
                raw = prop.id == TITLE or prop.type in ("checkbox", "multi_select")
                self.SetCellValue(r, c, stored if raw else show_value(prop, stored))
                if row.id in locked:
                    self.SetReadOnly(r, c, True)
        if rows and cursor[0] >= 0:
            self.SetGridCursor(min(cursor[0], len(rows) - 1), min(cursor[1], len(columns) - 1))
        self.fit_columns()

    def set_theme(self, theme):
        self.theme = theme
        self.SetDefaultCellBackgroundColour(theme["back"])
        self.SetDefaultCellTextColour(theme["text"])
        self.SetGridLineColour(theme["line"])
        self.SetCellHighlightColour(theme["accent"])
        self.add_property.set_theme(theme)
        self.add_row.set_theme(theme)
        color_scrollbar(self, theme)
        self.ForceRefresh()

    # --- Sizes ---

    def fit_columns(self):
        """The columns shrink to fit the window; the remaining width goes to the name."""
        free = self.GetClientSize().width - MARGIN
        others = len(self.columns) - 1
        width = max(px(100), min(px(180), (free - px(220)) // max(others, 1)))
        for c in range(self.GetNumberCols()):
            self.SetColSize(c, width if c else max(px(200), min(px(360), free - width * others)))
        self.place_buttons()

    def place_buttons(self):
        """The buttons are inside the table and scroll with it."""
        width = sum(self.GetColSize(c) for c in range(self.GetNumberCols()))
        x, y = self.CalcScrolledPosition(width, self.GetNumberRows() * ROW_HEIGHT)
        self.add_property.SetPosition((x + px(6), 3))
        self.add_row.SetPosition((self.CalcScrolledPosition(0, 0)[0], y + px(4)))

    def on_size(self, event):
        event.Skip()
        self.fit_columns()

    # --- Mouse ---

    def row_under(self, event):
        return self.YToRow(self.CalcUnscrolledPosition(event.GetPosition()).y)

    def set_hovered(self, row):
        if row != self.hovered:
            self.hovered = row
            self.GetGridWindow().Refresh()

    def on_motion(self, event):
        event.Skip()
        self.set_hovered(self.row_under(event))

    def on_click(self, event):
        row = self.row_under(event)
        if row >= 0 and open_button(self.CellToRect(row, 0)).Contains(
            self.CalcUnscrolledPosition(event.GetPosition())
        ):
            self.on_open(row)
            return
        event.Skip()
        column = self.XToCol(self.CalcUnscrolledPosition(event.GetPosition()).x)
        if row >= 0 and column >= 0 and self.is_choice(column):
            wx.CallAfter(self.on_choose, row, column)  # let the cell be selected first

    def is_choice(self, column):
        return self.columns[column].type in CHOSEN

    def on_key(self, event):
        """Enter, space and F2 open the menu in a select or date cell."""
        row, column = self.GetGridCursorRow(), self.GetGridCursorCol()
        keys = (wx.WXK_RETURN, wx.WXK_NUMPAD_ENTER, wx.WXK_SPACE, wx.WXK_F2)
        if event.GetKeyCode() in keys and row >= 0 and column >= 0 and self.is_choice(column):
            self.on_choose(row, column)
        else:
            event.Skip()

    # --- Headings ---

    def on_paint_header(self, event):
        window, theme = event.GetEventObject(), self.theme
        dc = wx.PaintDC(window)
        dc.SetBackground(wx.Brush(theme["back"]))
        dc.Clear()
        dc.SetPen(wx.Pen(theme["line"]))
        left = self.CalcScrolledPosition(0, 0)[0]  # negative if the page was scrolled sideways
        for c, prop in enumerate(self.columns):
            x, width = left + self.GetColLeft(c), self.GetColSize(c)
            dc.DrawLine(x + width - 1, 0, x + width - 1, ROW_HEIGHT)
            draw_icon(
                dc,
                "title" if prop.id == TITLE else prop.type,
                wx.Rect(x + px(8), 0, px(18), ROW_HEIGHT),
                theme["faint"],
            )
            dc.SetFont(ui_font())
            draw_text(dc, prop.name, wx.Rect(x + px(32), 0, width - px(40), ROW_HEIGHT))
        dc.DrawLine(0, ROW_HEIGHT - 1, window.GetSize().width, ROW_HEIGHT - 1)
