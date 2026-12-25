"""Veritabanının tablo görünümü. wx.grid.Grid düzenlemeyi yapar, görünen her şeyi biz çizeriz."""
import wx
import wx.grid

from core.database import TITLE, show_value
from ui.theme import THEME, color_scrollbar
from ui.widgets import FlatButton, draw_check, draw_icon, draw_round, draw_tag, draw_text, ui_font

ROW_HEIGHT = 34
MARGIN = 44    # sağda "+", altta "+ Yeni sayfa" düğmesinin yeri
TAG_COLORS = ("red_back", "yellow_back", "green_back", "blue_back", "purple_back", "orange_back", "pink_back", "brown_back")


def tag_color(property, value):
    """Seçeneğin sırasına göre renk; silinmiş seçenek gri."""
    if value not in property.options:
        return "gray_back"
    return TAG_COLORS[property.options.index(value) % len(TAG_COLORS)]


def open_button(cell):
    """Ad hücresinin sağındaki "Aç" düğmesinin yeri."""
    return wx.Rect(cell.x + cell.width - 44, cell.y + 5, 38, 24)


class CellRenderer(wx.grid.GridCellRenderer):
    """Hücreyi özelliğin türüne göre çizer."""

    def __init__(self, property):
        super().__init__()
        self.property = property

    def Draw(self, grid, attr, dc, rect, row, col, selected):
        theme, type, value = grid.theme, self.property.type, grid.GetCellValue(row, col)
        dc.SetPen(wx.TRANSPARENT_PEN)
        dc.SetBrush(wx.Brush(theme["select" if selected else "back"]))
        dc.DrawRectangle(rect)
        inner = wx.Rect(rect.x + 8, rect.y, rect.width - 16, rect.height)
        dc.SetFont(ui_font())
        dc.SetTextForeground(theme["text"])
        if self.property.id == TITLE:
            self.draw_title(grid, dc, rect, inner, value, grid.icons[row], row == grid.hovered)
        elif type == "checkbox":
            draw_check(dc, inner.x, rect.y + (rect.height - 16) // 2, bool(value), theme)
        elif type == "select" and value:
            draw_tag(dc, value, inner, theme[tag_color(self.property, value)], theme["text"])
        else:
            draw_text(dc, value, inner, wx.ALIGN_RIGHT if type == "number" else wx.ALIGN_LEFT)

    def draw_title(self, grid, dc, rect, inner, value, icon, hovered):
        theme = grid.theme
        draw_icon(dc, icon, wx.Rect(inner.x, inner.y, 18, inner.height), theme["faint"])
        dc.SetFont(ui_font(weight=600))
        dc.SetTextForeground(theme["text"])
        draw_text(dc, value, wx.Rect(inner.x + 24, inner.y, inner.width - 24 - (40 if hovered else 0), inner.height))
        if hovered:
            button = open_button(rect)
            draw_round(dc, button, 4, theme["popup"], theme["line"])
            dc.SetFont(ui_font(9))
            dc.SetTextForeground(theme["soft"])
            dc.DrawLabel("Aç", button, wx.ALIGN_CENTRE)

    def GetBestSize(self, grid, attr, dc, row, col):
        return dc.GetTextExtent(grid.GetCellValue(row, col)) + wx.Size(40, 8)

    def Clone(self):
        return CellRenderer(self.property)


class Table(wx.grid.Grid):
    def __init__(self, parent, on_open):
        super().__init__(parent, style=wx.WANTS_CHARS | wx.BORDER_NONE)
        self.on_open = on_open    # satırın sırasıyla çağrılır
        self.theme = THEME
        self.icons = []           # her satırın sayfa simgesi
        self.columns = []         # sütunlardaki özellikler
        self.hovered = -1         # farenin altındaki satır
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
        self.add_row = FlatButton(body, "Yeni sayfa", "add")
        header.Bind(wx.EVT_PAINT, self.on_paint_header)
        body.Bind(wx.EVT_MOTION, self.on_motion)
        body.Bind(wx.EVT_LEAVE_WINDOW, lambda event: self.set_hovered(-1))
        body.Bind(wx.EVT_LEFT_DOWN, self.on_click)
        self.Bind(wx.EVT_SIZE, self.on_size)
        self.Bind(wx.grid.EVT_GRID_COL_SIZE, lambda event: self.place_buttons())

    def fill(self, columns, rows, page_icons):
        cursor = self.GetGridCursorRow(), self.GetGridCursorCol()
        if self.GetNumberRows():
            self.DeleteRows(0, self.GetNumberRows())
        if self.GetNumberCols():
            self.DeleteCols(0, self.GetNumberCols())
        self.columns = columns
        self.icons = [page_icons.get(row.id) or "page" for row in rows]
        self.AppendCols(len(columns))
        self.AppendRows(len(rows))
        for c, property in enumerate(columns):
            self.SetColLabelValue(c, property.name)
            attr = wx.grid.GridCellAttr()
            attr.SetRenderer(CellRenderer(property))
            if property.type == "checkbox":
                attr.SetEditor(wx.grid.GridCellBoolEditor())
            self.SetColAttr(c, attr)
            for r, row in enumerate(rows):
                self.fill_cell(r, c, property, row.value(property.id))
        if rows and cursor[0] >= 0:
            self.SetGridCursor(min(cursor[0], len(rows) - 1), min(cursor[1], len(columns) - 1))
        self.fit_columns()

    def fill_cell(self, r, c, property, stored):
        if property.type == "select":
            choices = [""] + property.options
            if stored not in choices:    # seçeneği silinmiş değer kaybolmasın
                choices.append(stored)
            self.SetCellEditor(r, c, wx.grid.GridCellChoiceEditor(choices))
        raw = property.id == TITLE or property.type == "checkbox"
        self.SetCellValue(r, c, stored if raw else show_value(property, stored))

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

    # --- Ölçüler ---

    def fit_columns(self):
        """Sütunlar pencereye sığacak kadar daralır, kalan genişlik ada verilir."""
        free = self.GetClientSize().width - MARGIN
        others = len(self.columns) - 1
        width = max(100, min(180, (free - 220) // max(others, 1)))
        for c in range(self.GetNumberCols()):
            self.SetColSize(c, width if c else max(200, min(360, free - width * others)))
        self.place_buttons()

    def place_buttons(self):
        """Düğmeler tablonun içinde durur ve onunla birlikte kayar."""
        width = sum(self.GetColSize(c) for c in range(self.GetNumberCols()))
        x, y = self.CalcScrolledPosition(width, self.GetNumberRows() * ROW_HEIGHT)
        self.add_property.SetPosition((x + 6, 3))
        self.add_row.SetPosition((self.CalcScrolledPosition(0, 0)[0], y + 4))

    def on_size(self, event):
        event.Skip()
        self.fit_columns()

    # --- Fare ---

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
        if row >= 0 and open_button(self.CellToRect(row, 0)).Contains(self.CalcUnscrolledPosition(event.GetPosition())):
            self.on_open(row)
        else:
            event.Skip()

    # --- Başlıklar ---

    def on_paint_header(self, event):
        window, theme = event.GetEventObject(), self.theme
        dc = wx.PaintDC(window)
        dc.SetBackground(wx.Brush(theme["back"]))
        dc.Clear()
        dc.SetPen(wx.Pen(theme["line"]))
        left = self.CalcScrolledPosition(0, 0)[0]    # sayfa yana kaydırıldıysa eksi
        for c, property in enumerate(self.columns):
            x, width = left + self.GetColLeft(c), self.GetColSize(c)
            dc.DrawLine(x + width - 1, 0, x + width - 1, ROW_HEIGHT)
            draw_icon(dc, "title" if property.id == TITLE else property.type, wx.Rect(x + 8, 0, 18, ROW_HEIGHT), theme["faint"])
            dc.SetFont(ui_font())
            draw_text(dc, property.name, wx.Rect(x + 32, 0, width - 40, ROW_HEIGHT))
        dc.DrawLine(0, ROW_HEIGHT - 1, window.GetSize().width, ROW_HEIGHT - 1)
