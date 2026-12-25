"""Satırlarını kart olarak çizen liste: veritabanının liste ve pano görünümü, sürüm geçmişi."""
import wx

from ui.theme import BODY_FONT, GAP, LIGHT, color_scrollbar, face

LINE_HEIGHT = 22


def draw_text(dc, text, rect):
    """Yazıyı dikeyde ortalar; sığmazsa sonunu … ile kısaltır."""
    text = wx.Control.Ellipsize(text, dc, wx.ELLIPSIZE_END, rect.width, wx.ELLIPSIZE_FLAGS_NONE)
    dc.DrawLabel(text, rect, wx.ALIGN_CENTRE_VERTICAL)


def draw_tag(dc, text, rect, color):
    """Yazıyı renkli etiket olarak çizer."""
    width = min(dc.GetTextExtent(text).width + 12, rect.width)
    dc.SetPen(wx.TRANSPARENT_PEN)
    dc.SetBrush(wx.Brush(color))
    dc.DrawRectangle(rect.x, rect.y + 2, width, rect.height - 4)
    draw_text(dc, text, wx.Rect(rect.x + 6, rect.y, width - 12, rect.height))


class CardList(wx.VListBox):
    """cards: (başlık, [(değer yazısı, etiket rengi ya da "")]) listesi."""

    def __init__(self, parent, cards):
        super().__init__(parent, style=wx.BORDER_NONE)
        self.cards = cards
        self.theme = LIGHT
        self.title_font = wx.Font(wx.FontInfo(10).FaceName(face(BODY_FONT)).Bold())
        self.value_font = wx.Font(wx.FontInfo(9).FaceName(face(BODY_FONT)))
        self.SetItemCount(len(cards))

    def set_theme(self, theme):
        self.theme = theme
        self.SetBackgroundColour(theme["column"])
        color_scrollbar(self, theme)
        self.Refresh()

    def row_at(self, point):
        """Noktadaki kartın sırası ya da wx.NOT_FOUND. (VListBox'ın HitTest'i satır değil, pencere bölgesi verir.)"""
        return self.VirtualHitTest(point[1])

    def OnMeasureItem(self, n):
        return GAP + 12 + LINE_HEIGHT * (1 + len(self.cards[n][1]))

    def OnDrawBackground(self, dc, rect, n):
        """Kartın zemini; üstte ve yanlarda sütunun rengi görünür."""
        dc.SetPen(wx.Pen(self.theme["accent" if self.IsSelected(n) else "line"]))
        dc.SetBrush(wx.Brush(self.theme["select" if self.IsSelected(n) else "card"]))
        dc.DrawRectangle(rect.x + GAP, rect.y + GAP, rect.width - 2 * GAP, rect.height - GAP)

    def OnDrawItem(self, dc, rect, n):
        title, values = self.cards[n]
        line = wx.Rect(rect.x + GAP + 10, rect.y + GAP + 6, rect.width - 2 * GAP - 20, LINE_HEIGHT)
        dc.SetFont(self.title_font)
        dc.SetTextForeground(self.theme["card_text"])
        draw_text(dc, title, line)
        dc.SetFont(self.value_font)
        for text, color in values:
            line.y += LINE_HEIGHT
            dc.SetTextForeground(self.theme["card_text" if color or self.IsSelected(n) else "faint"])
            if color:
                draw_tag(dc, text, line, self.theme[color])
            else:
                draw_text(dc, text, line)
