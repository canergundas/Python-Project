"""A list that draws its own rows: the board's cards, the list view and the version history."""

import wx

from ui.theme import GAP, THEME, color_scrollbar, px
from ui.widgets import draw_icon, draw_round, draw_tag, draw_text, tag_width, ui_font

LINE_HEIGHT = px(24)
FLAT_HEIGHT = px(34)


class CardList(wx.VListBox):
    """cards: list of (title, [(value text, tag color or "")], icon); the icon is optional.

    flat: plain rows instead of cards, with the values on the right. add: a "+ New page" row at the
    end.
    """

    def __init__(self, parent, cards, flat=False, add=False, back="back"):
        super().__init__(parent, style=wx.BORDER_NONE)
        self.cards, self.flat, self.back = cards, flat, back
        self.theme = THEME
        self.hovered = wx.NOT_FOUND
        self.SetItemCount(len(cards) + add)
        self.Bind(
            wx.EVT_MOTION, lambda event: self.set_hovered(event, self.row_at(event.GetPosition()))
        )
        self.Bind(wx.EVT_LEAVE_WINDOW, lambda event: self.set_hovered(event, wx.NOT_FOUND))

    def set_theme(self, theme):
        self.theme = theme
        self.set_drop(False)
        color_scrollbar(self, theme)

    def set_drop(self, active):
        """Colors the background while a dragged card is over this column."""
        self.SetBackgroundColour(self.theme["drop" if active else self.back])
        self.Refresh()

    def set_hovered(self, event, n):
        event.Skip()
        if n != self.hovered:
            self.hovered = n
            self.Refresh()

    def row_at(self, point):
        """The position of the row at the point, or wx.NOT_FOUND.

        VListBox's own HitTest gives a window region, not a row.
        """
        return self.VirtualHitTest(point[1])

    def OnMeasureItem(self, n):
        if self.flat or n == len(self.cards):
            return FLAT_HEIGHT
        return GAP + px(16) + LINE_HEIGHT * (1 + len(self.cards[n][1]))

    def OnDrawBackground(self, dc, rect, n):
        pass  # OnDrawItem draws the background

    def OnDrawItem(self, dc, rect, n):
        theme, lit = self.theme, n == self.hovered or self.IsSelected(n)
        if n == len(self.cards):
            if lit:
                draw_round(dc, rect, px(6), theme["hover"])
            draw_icon(
                dc, "add", wx.Rect(rect.x + px(8), rect.y, px(18), rect.height), theme["faint"]
            )
            dc.SetFont(ui_font())
            draw_text(
                dc, "New page", wx.Rect(rect.x + px(32), rect.y, rect.width - px(32), rect.height)
            )
        elif self.flat:
            if lit:
                draw_round(dc, rect, px(6), theme["hover"])
            self.draw_flat(
                dc,
                wx.Rect(rect.x + px(8), rect.y, rect.width - px(16), rect.height),
                *self.cards[n],
            )
        else:
            card = wx.Rect(rect.x, rect.y, rect.width, rect.height - GAP)
            draw_round(
                dc,
                card,
                px(8),
                theme["hover" if lit else "card"],
                theme["accent" if self.IsSelected(n) else "line"],
            )
            self.draw_card(
                dc,
                wx.Rect(card.x + px(10), card.y + px(8), card.width - px(20), LINE_HEIGHT),
                *self.cards[n],
            )

    def draw_title(self, dc, title, line, icon):
        x = 0
        if icon:
            draw_icon(dc, icon, wx.Rect(line.x, line.y, px(18), line.height), self.theme["faint"])
            x = px(24)
        dc.SetFont(ui_font(weight=500 if self.flat else 600))
        dc.SetTextForeground(self.theme["text"])
        draw_text(dc, title, wx.Rect(line.x + x, line.y, line.width - x, line.height))

    def draw_card(self, dc, line, title, values, icon=""):
        self.draw_title(dc, title, line, icon)
        for text, color in values:
            line.y += LINE_HEIGHT
            self.draw_value(dc, text, color, line)

    def draw_flat(self, dc, line, title, values, icon=""):
        """The values are placed from right to left; the title gets the remaining space."""
        dc.SetFont(ui_font(9))
        for text, color in reversed(values):
            width = tag_width(dc, text)
            if line.width - width < px(160):  # leaves space for the title in a narrow window
                break
            self.draw_value(
                dc, text, color, wx.Rect(line.x + line.width - width, line.y, width, line.height)
            )
            line.width -= width + px(6)
        self.draw_title(dc, title, line, icon)

    def draw_value(self, dc, text, color, line):
        dc.SetFont(ui_font(9))
        if color:
            draw_tag(dc, text, line, self.theme[color], self.theme["text"])
        else:
            dc.SetTextForeground(self.theme["soft"])
            draw_text(dc, text, line)


class ColumnHeading(wx.Panel):
    """The heading of a board column: the colored tag of the option and the number of cards."""

    def __init__(self, parent, name, color, count):
        super().__init__(parent, size=(-1, px(32)))
        self.name, self.color, self.count = name, color, count
        self.theme = THEME
        self.Bind(wx.EVT_PAINT, self.on_paint)

    def set_theme(self, theme):
        self.theme = theme
        self.SetBackgroundColour(theme["back"])

    def on_paint(self, event):
        dc = wx.PaintDC(self)
        dc.SetFont(ui_font())
        width, height = self.GetClientSize()
        used = draw_tag(
            dc,
            self.name,
            wx.Rect(0, 0, width - px(40), height),
            self.theme[self.color],
            self.theme["text"],
        )
        dc.SetTextForeground(self.theme["faint"])
        draw_text(dc, str(self.count), wx.Rect(used + px(8), 0, px(32), height))
