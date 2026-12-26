"""Simge seçme penceresi: üstte arama, altta emojiler."""
import random

import wx

from core.emojis import find_emojis
from ui.popup import Popup
from ui.theme import GAP, color_scrollbar, px
from ui.theme import THEME as theme
from ui.widgets import draw_icon, draw_round, draw_text, ui_font

COLUMNS, CELL = 10, px(36)
HEIGHT = px(380)
STEPS = {wx.WXK_LEFT: -1, wx.WXK_RIGHT: 1, wx.WXK_UP: -COLUMNS, wx.WXK_DOWN: COLUMNS}


class EmojiList(wx.VListBox):
    """Her satırda ya bir bölüm adı ya da en çok COLUMNS emoji vardır."""

    def __init__(self, parent):
        super().__init__(parent, style=wx.BORDER_NONE)
        self.rows, self.emojis = [], []
        self.chosen = 0    # emojis içindeki sıra
        self.SetBackgroundColour(theme["popup"])
        color_scrollbar(self, theme)

    def fill(self, sections):
        """rows: bölüm adı ya da (ilk emojinin sırası, emojiler)."""
        self.rows, self.emojis, self.chosen = [], [], 0
        for name, emojis in sections:
            self.rows.append(name)
            for i in range(0, len(emojis), COLUMNS):
                self.rows.append((len(self.emojis), emojis[i:i + COLUMNS]))
                self.emojis += emojis[i:i + COLUMNS]
        self.SetItemCount(len(self.rows))
        self.Refresh()

    def choose(self, n):
        if 0 <= n < len(self.emojis) and n != self.chosen:
            self.chosen = n
            self.Refresh()

    def step(self, amount):
        self.choose(self.chosen + amount)
        row = next((i for i, row in enumerate(self.rows)
                    if isinstance(row, tuple) and row[0] <= self.chosen < row[0] + len(row[1])), None)
        if row is not None and not self.IsRowVisible(row):
            self.ScrollToRow(row)

    def at(self, point):
        """Noktadaki emojinin sırası; yoksa -1."""
        n, column = self.VirtualHitTest(point.y), (point.x - GAP) // CELL
        if n == wx.NOT_FOUND or isinstance(self.rows[n], str) or not 0 <= column < len(self.rows[n][1]):
            return -1
        return self.rows[n][0] + column

    def OnMeasureItem(self, n):
        return px(28) if isinstance(self.rows[n], str) else CELL

    def OnDrawBackground(self, dc, rect, n):
        pass    # seçim satırın değil, tek emojinin zeminidir

    def OnDrawItem(self, dc, rect, n):
        if isinstance(self.rows[n], str):
            dc.SetFont(ui_font(9))
            dc.SetTextForeground(theme["faint"])
            draw_text(dc, self.rows[n], wx.Rect(rect.x + GAP + px(6), rect.y, rect.width, rect.height))
            return
        first, emojis = self.rows[n]
        for i, emoji in enumerate(emojis):
            cell = wx.Rect(rect.x + GAP + i * CELL, rect.y, CELL, CELL)
            if first + i == self.chosen:
                draw_round(dc, cell, px(6), theme["hover"])
            draw_icon(dc, emoji, cell, theme["text"], 16)


class EmojiPicker(Popup):
    def __init__(self, parent, on_pick, removable):
        """on_pick(emoji): seçilince çağrılır; "Kaldır" düğmesi boş metin gönderir."""
        super().__init__(parent, "Simge ara…")
        self.on_pick = on_pick
        self.list = EmojiList(self.body)
        self.remove = self.button("Kaldır", lambda: self.pick(""))
        self.remove.Show(removable)
        top = wx.BoxSizer(wx.HORIZONTAL)
        top.Add(self.box, 1, wx.ALIGN_CENTRE_VERTICAL | wx.LEFT, px(6))
        top.Add(self.button("Rastgele", lambda: self.pick(random.choice(self.list.emojis or [""]))))
        top.Add(self.remove)
        sizer = wx.BoxSizer(wx.VERTICAL)
        sizer.Add(top, 0, wx.EXPAND | wx.ALL, GAP)
        sizer.Add(self.list, 1, wx.EXPAND | wx.BOTTOM, GAP)
        self.body.SetSizer(sizer)
        self.finish((COLUMNS * CELL + 2 * GAP + px(20), HEIGHT))    # 20: kaydırma çubuğu
        self.search()
        self.box.Bind(wx.EVT_TEXT, lambda event: self.search())
        self.list.Bind(wx.EVT_MOTION, lambda event: self.list.choose(self.list.at(event.GetPosition())))
        self.list.Bind(wx.EVT_LEFT_UP, self.on_click)

    def search(self):
        self.list.fill(find_emojis(self.box.GetValue().strip()) or [("Sonuç yok", [])])

    def pick(self, emoji):
        self.close()
        wx.CallAfter(self.on_pick, emoji)

    def on_click(self, event):
        n = self.list.at(event.GetPosition())
        if n >= 0:
            self.pick(self.list.emojis[n])

    def on_key(self, key):
        if key in STEPS and (key in (wx.WXK_UP, wx.WXK_DOWN) or not self.box.GetValue()):    # yazı varken yan oklar imleci oynatır
            self.list.step(STEPS[key])
        elif key in (wx.WXK_RETURN, wx.WXK_NUMPAD_ENTER) and self.list.emojis:
            self.pick(self.list.emojis[self.list.chosen])
        else:
            return False
        return True


def pick_emoji(window, on_pick, point, removable=False):
    EmojiPicker(window.GetTopLevelParent(), on_pick, removable).open(point)
