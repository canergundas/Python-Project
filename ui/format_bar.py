"""The bar above selected text: block type, bold, italic, underline, strikethrough, code, color."""

import wx

from core.styles import BOLD, CODE, ITALIC, STRIKE, UNDERLINE, has_style, letter_color
from ui.slash_menu import TYPES
from ui.theme import THEME, px, round_corners
from ui.widgets import draw_icon, draw_round, draw_text, ui_font

HEIGHT = px(36)
TYPE_WIDTH, COLOR_WIDTH, WIDTH = px(124), px(44), px(30)
STYLES = [
    ("B", BOLD, "Bold (Ctrl+B)"),
    ("I", ITALIC, "Italic (Ctrl+I)"),
    ("U", UNDERLINE, "Underline (Ctrl+U)"),
    ("S", STRIKE, "Strikethrough (Ctrl+Shift+S)"),
    ("</>", CODE, "Code (Ctrl+E)"),
]


class FormatBar(wx.PopupWindow):
    """Does not take the keyboard focus; the selection stays in the text box."""

    def __init__(self, parent, on_type, on_style, on_color):
        super().__init__(parent)
        self.on_type, self.on_style, self.on_color = on_type, on_style, on_color
        self.theme = THEME
        self.row = self.block = None  # the row with the selection, and its block
        self.start = self.end = 0
        self.hovered = -1
        self.SetSize((TYPE_WIDTH + WIDTH * len(STYLES) + COLOR_WIDTH + px(8), HEIGHT))
        self.SetBackgroundStyle(wx.BG_STYLE_PAINT)
        round_corners(self)
        self.Bind(wx.EVT_PAINT, self.on_paint)
        self.Bind(wx.EVT_MOTION, self.on_motion)
        self.Bind(wx.EVT_LEAVE_WINDOW, lambda event: self.set_hovered(-1))
        self.Bind(wx.EVT_LEFT_DOWN, self.on_click)

    def show_above(self, row, block, start, end):
        self.row, self.block, self.start, self.end = row, block, start, end
        box = row.box
        first = box.ClientToScreen(box.PositionToCoords(box.to_position(start)))
        # Goes below if it does not fit above
        self.Position((first.x - px(8), first.y - px(6)), (0, box.GetCharHeight() + px(12)))
        if self.GetPosition().y > first.y and first.y - HEIGHT - px(6) > 0:
            self.SetPosition((self.GetPosition().x, first.y - HEIGHT - px(6)))
        self.Refresh()
        self.Show()

    def cell(self, n):
        """The place of part n: first the type, then the styles, the color last."""
        if n == 0:
            return wx.Rect(px(4), px(4), TYPE_WIDTH, HEIGHT - px(8))
        width = WIDTH if n <= len(STYLES) else COLOR_WIDTH
        return wx.Rect(px(4) + TYPE_WIDTH + WIDTH * (n - 1), px(4), width, HEIGHT - px(8))

    def cell_at(self, point):
        return next((n for n in range(len(STYLES) + 2) if self.cell(n).Contains(point)), -1)

    def set_hovered(self, n):
        if n != self.hovered:
            self.hovered = n
            self.SetToolTip(
                "Turn into"
                if n == 0
                else STYLES[n - 1][2]
                if 0 < n <= len(STYLES)
                else "Text color"
            )
            self.Refresh()

    def on_motion(self, event):
        self.set_hovered(self.cell_at(event.GetPosition()))

    def on_click(self, event):
        n = self.cell_at(event.GetPosition())
        if n == 0:
            self.on_type(self.ClientToScreen((0, HEIGHT + px(4))))
        elif 0 < n <= len(STYLES):
            self.on_style(STYLES[n - 1][1])
        elif n > 0:
            self.on_color(self.ClientToScreen((self.cell(n).x, HEIGHT + px(4))))

    def on_paint(self, event):
        theme, block = self.theme, self.block
        dc = wx.AutoBufferedPaintDC(self)
        dc.SetBackground(wx.Brush(theme["popup"]))
        dc.SetPen(wx.Pen(theme["line"]))
        dc.SetBrush(wx.Brush(theme["popup"]))
        dc.DrawRectangle(self.GetClientRect())
        if block is None:
            return
        if self.hovered >= 0:
            draw_round(dc, self.cell(self.hovered), px(6), theme["hover"])
        place = self.cell(0)
        dc.SetFont(ui_font())
        dc.SetTextForeground(theme["text"])
        name = next((name for name, block_type in TYPES if block_type == block.type), "")
        draw_text(dc, name, wx.Rect(place.x + px(8), place.y, place.width - px(28), place.height))
        draw_icon(
            dc,
            "down",
            wx.Rect(place.x + place.width - px(20), place.y, px(16), place.height),
            theme["faint"],
            7,
        )
        for n, (label, style, tip) in enumerate(STYLES, 1):
            on = has_style(block.text, block.styles, self.start, self.end, style)
            font = wx.Font(ui_font(11 if style != CODE else 9, 600 if style == BOLD else 400))
            font.SetStyle(wx.FONTSTYLE_ITALIC if style == ITALIC else wx.FONTSTYLE_NORMAL)
            font.SetUnderlined(style == UNDERLINE)
            font.SetStrikethrough(style == STRIKE)
            dc.SetFont(font)
            dc.SetTextForeground(theme["accent" if on else "text"])
            dc.DrawLabel(label, self.cell(n), wx.ALIGN_CENTRE)
        color, place = letter_color(block.styles, self.start), self.cell(len(STYLES) + 1)
        box = wx.Rect(place.x + px(6), place.y + px(5), px(18), px(18))
        draw_round(
            dc, box, px(4), theme[color if color.endswith("_back") else "popup"], theme["line"]
        )
        dc.SetFont(ui_font(9.5, 600))
        dc.SetTextForeground(theme[color if color and not color.endswith("_back") else "text"])
        dc.DrawLabel("A", box, wx.ALIGN_CENTRE)
        draw_icon(
            dc, "down", wx.Rect(place.x + px(25), place.y, px(16), place.height), theme["faint"], 7
        )
