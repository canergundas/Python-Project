"""The gallery view of a database.

Each card has an image or the start of the text on top, the title and values below.
"""

import wx

from ui.pictures import fill_area, read_image
from ui.theme import THEME, color_scrollbar, px
from ui.widgets import draw_icon, draw_round, draw_tag, draw_text, ui_font

# A card is at least this wide, the remaining space is shared
CARD_WIDTH, SPACE = px(250), px(14)
COVER = px(150)
LINE = px(24)
ENTER = (wx.WXK_RETURN, wx.WXK_NUMPAD_ENTER)


class Gallery(wx.VScrolledWindow):
    """As many cards in each row as fit. The last card is "+ New page"."""

    def __init__(self, parent, on_open, on_new, on_menu):
        super().__init__(parent, style=wx.WANTS_CHARS)
        self.on_open, self.on_new, self.on_menu = on_open, on_new, on_menu
        self.theme = THEME
        self.rows, self.cards = [], []  # database rows, and cards as (title, values, icon)
        self.previews, self.covers = {}, {}
        self.load = None  # load(image name): the content of the file
        # Covers cut to the width of the card, {image name: wx.Bitmap or None}
        self.bitmaps = {}
        self.hovered = -1
        self.SetBackgroundStyle(wx.BG_STYLE_PAINT)
        self.Bind(wx.EVT_PAINT, self.on_paint)
        self.Bind(wx.EVT_SIZE, self.on_size)
        self.Bind(wx.EVT_MOTION, lambda event: self.set_hovered(self.card_at(event.GetPosition())))
        self.Bind(wx.EVT_LEAVE_WINDOW, lambda event: self.set_hovered(-1))
        self.Bind(wx.EVT_LEFT_UP, lambda event: self.click(self.card_at(event.GetPosition())))
        self.Bind(wx.EVT_RIGHT_UP, self.on_right_click)
        self.Bind(wx.EVT_KEY_DOWN, self.on_key)

    def fill(self, rows, cards, previews, covers, load):
        """previews: {row id: start of the text}.

        covers: {row id: image name}; load(name): content of the image.
        """
        self.rows, self.cards, self.previews, self.covers, self.load = (
            rows,
            cards,
            previews,
            covers,
            load,
        )
        self.hovered = -1
        self.arrange()

    def cover(self, page_id, width):
        """The cover of the card, or None.

        Large photos open slowly, so only those of visible cards are read.
        """
        name = self.covers.get(page_id)
        if name and name not in self.bitmaps:
            image = read_image(self.load(name))
            self.bitmaps[name] = image and wx.Bitmap(fill_area(image, width, COVER - 1))
        return self.bitmaps.get(name)

    def set_theme(self, theme):
        self.theme = theme
        color_scrollbar(self, theme)
        self.Refresh()

    # --- Places ---

    def columns(self):
        return max((self.GetClientSize().width + SPACE) // (CARD_WIDTH + SPACE), 1)

    def card_width(self):
        return max(
            (self.GetClientSize().width - SPACE * (self.columns() - 1)) // self.columns(), px(60)
        )

    def OnGetRowHeight(self, r):
        """A row is as tall as its card with the most values."""
        first = r * self.columns()
        return (
            COVER
            + LINE
            * (
                1
                + max(
                    (len(card[1]) for card in self.cards[first : first + self.columns()]),
                    default=0,
                )
            )
            + px(16)
            + SPACE
        )

    def arrange(self):
        # Rounded up; +1: the "New page" card
        self.SetRowCount(-(-(len(self.cards) + 1) // self.columns()))
        self.Refresh()

    def on_size(self, event):
        event.Skip()
        self.bitmaps = {}
        self.arrange()

    def card_rect(self, n):
        """The place of the card in the window; None if its row is not visible."""
        r, c = divmod(n, self.columns())
        first = self.GetVisibleRowsBegin()
        if not first <= r < self.GetVisibleRowsEnd():
            return None
        y = sum(self.OnGetRowHeight(i) for i in range(first, r))
        return wx.Rect(
            c * (self.card_width() + SPACE), y, self.card_width(), self.OnGetRowHeight(r) - SPACE
        )

    def card_at(self, point):
        for n in range(len(self.cards) + 1):
            rect = self.card_rect(n)
            if rect and rect.Contains(point):
                return n
        return -1

    # --- Mouse and keyboard ---

    def set_hovered(self, n):
        if n != self.hovered:
            self.hovered = n
            self.Refresh()

    def click(self, n):
        if n == len(self.rows):
            self.on_new()
        elif n >= 0:
            self.on_open(self.rows[n].id)

    def on_right_click(self, event):
        n = self.card_at(event.GetPosition())
        if 0 <= n < len(self.rows):
            self.on_menu(self.rows[n])

    def on_key(self, event):
        steps = {
            wx.WXK_LEFT: -1,
            wx.WXK_RIGHT: 1,
            wx.WXK_UP: -self.columns(),
            wx.WXK_DOWN: self.columns(),
        }
        if event.GetKeyCode() in steps:
            n = min(max(self.hovered + steps[event.GetKeyCode()], 0), len(self.cards))
            if self.card_rect(n) is None:
                self.ScrollToRow(n // self.columns())
            self.set_hovered(n)
        elif event.GetKeyCode() in ENTER:
            self.click(self.hovered)
        else:
            event.Skip()

    # --- Drawing ---

    def on_paint(self, event):
        dc = wx.AutoBufferedPaintDC(self)
        dc.SetBackground(wx.Brush(self.theme["back"]))
        dc.Clear()
        for n in range(len(self.cards) + 1):
            rect = self.card_rect(n)
            if rect and n < len(self.cards):
                self.draw_card(dc, n, rect)
            elif rect:
                self.draw_new(dc, rect)

    def draw_new(self, dc, rect):
        draw_round(
            dc,
            rect,
            px(8),
            self.theme["hover" if self.hovered == len(self.cards) else "back"],
            self.theme["line"],
        )
        dc.SetFont(ui_font())
        dc.SetTextForeground(self.theme["faint"])
        dc.DrawLabel("+ New page", rect, wx.ALIGN_CENTRE)

    def draw_card(self, dc, n, rect):
        theme, page_id = self.theme, self.rows[n].id
        title, values, icon = self.cards[n]
        draw_round(dc, rect, px(8), theme["hover" if n == self.hovered else "card"], theme["line"])
        cover = self.cover(page_id, rect.width - 3)
        if cover:
            dc.DrawBitmap(cover, rect.x + 1, rect.y + 1)
        else:
            dc.SetFont(ui_font(8.5))
            dc.SetTextForeground(theme["faint"])
            dc.SetClippingRegion(
                rect.x + px(12), rect.y + px(10), rect.width - px(24), COVER - px(18)
            )
            for i, line in enumerate(self.previews.get(page_id, "").split("\n")[:8]):
                draw_text(
                    dc,
                    line,
                    wx.Rect(
                        rect.x + px(12), rect.y + px(10) + i * px(17), rect.width - px(24), px(17)
                    ),
                )
            dc.DestroyClippingRegion()
        dc.SetPen(wx.Pen(theme["line"]))
        dc.DrawLine(rect.x + 1, rect.y + COVER, rect.x + rect.width - 2, rect.y + COVER)
        line = wx.Rect(rect.x + px(12), rect.y + COVER + px(8), rect.width - px(24), LINE)
        draw_icon(dc, icon, wx.Rect(line.x, line.y, px(18), LINE), theme["faint"])
        dc.SetFont(ui_font(weight=600))
        dc.SetTextForeground(theme["text"])
        draw_text(dc, title, wx.Rect(line.x + px(24), line.y, line.width - px(24), LINE))
        dc.SetFont(ui_font(9))
        for text, color in values:
            line.y += LINE
            if color:
                draw_tag(dc, text, line, theme[color], theme["text"])
            else:
                dc.SetTextForeground(theme["soft"])
                draw_text(dc, text, line)
