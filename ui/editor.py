"""Aşama 0: yalnızca metin bloklarıyla editör denemesi. Kayıt ve blok türü yok."""
import sys

import wx
from wx.lib.scrolledpanel import ScrolledPanel


class TextBox(wx.TextCtrl):
    """İçindeki yazıya göre boyu uzayan metin kutusu."""

    def __init__(self, parent, text):
        super().__init__(parent, value=text,
                         style=wx.TE_MULTILINE | wx.TE_NO_VSCROLL | wx.TE_RICH2 | wx.BORDER_NONE)

    def fit_height(self):
        """Gereken boyu ayarlar; boy değiştiyse True döndürür."""
        first = self.PositionToCoords(0).y
        last = self.PositionToCoords(self.GetLastPosition()).y
        height = last - first + self.GetCharHeight() + 8
        changed = height != self.GetMinSize().height
        self.SetMinSize((-1, height))
        return changed


class Editor(ScrolledPanel):
    def __init__(self, parent, texts):
        super().__init__(parent)
        self.SetBackgroundColour(wx.WHITE)
        self.boxes = []
        self.SetSizer(wx.BoxSizer(wx.VERTICAL))
        self.Freeze()
        for text in texts:
            self.add_box(len(self.boxes), text)
        self.Thaw()
        self.SetupScrolling(scroll_x=False)
        self.Bind(wx.EVT_SIZE, self.on_size)

    def add_box(self, i, text):
        box = TextBox(self, text)
        box.Bind(wx.EVT_KEY_DOWN, self.on_key)
        box.Bind(wx.EVT_TEXT, self.on_text)
        self.boxes.insert(i, box)
        self.GetSizer().Insert(i, box, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.TOP, 8)

    def on_text(self, event):
        if event.GetEventObject().fit_height():
            self.place_boxes()

    def on_size(self, event):
        event.Skip()
        wx.CallAfter(self.fit_all)

    def fit_all(self):
        self.Layout()            # önce genişlikler belli olur
        for box in self.boxes:
            box.fit_height()     # satır sayısı genişliğe bağlı
        self.place_boxes()

    def place_boxes(self):
        self.Layout()
        self.FitInside()         # kaydırma alanını toplam boya göre ayarlar

    def on_key(self, event):
        box = event.GetEventObject()
        i = self.boxes.index(box)
        key = event.GetKeyCode()
        start, end = box.GetSelection()
        if key in (wx.WXK_RETURN, wx.WXK_NUMPAD_ENTER):
            self.split(i)
        elif key == wx.WXK_BACK and start == end == 0:
            self.merge_up(i)
        elif key == wx.WXK_UP and not event.HasAnyModifiers() and i > 0 and self.on_edge_line(box, 0):
            self.go_to_line(box, self.boxes[i - 1], self.boxes[i - 1].GetLastPosition())
        elif (key == wx.WXK_DOWN and not event.HasAnyModifiers() and i < len(self.boxes) - 1
              and self.on_edge_line(box, box.GetLastPosition())):
            self.go_to_line(box, self.boxes[i + 1], 0)
        else:
            event.Skip()    # diğer tuşları metin kutusu kendisi işler

    def split(self, i):
        box = self.boxes[i]
        start, end = box.GetSelection()
        text = box.GetValue()
        box.SetValue(text[:start])
        self.add_box(i + 1, text[end:])
        self.place_boxes()
        self.boxes[i + 1].fit_height()
        self.place_boxes()
        self.focus(i + 1, 0)

    def merge_up(self, i):
        if i == 0:
            return
        above, box = self.boxes[i - 1], self.boxes.pop(i)
        cursor = above.GetLastPosition()
        above.SetValue(above.GetValue() + box.GetValue())
        self.focus(i - 1, cursor)
        box.Hide()
        self.GetSizer().Detach(box)
        wx.CallAfter(box.Destroy)    # kutu şu an kendi tuş olayının içinde, hemen silinemez
        self.place_boxes()

    def focus(self, i, cursor):
        self.boxes[i].SetFocus()
        self.boxes[i].SetInsertionPoint(cursor)

    def on_edge_line(self, box, edge):
        """İmleç, edge konumuyla aynı görünen satırda mı? (uzun metin birkaç satıra taşabilir)"""
        return box.PositionToCoords(box.GetInsertionPoint()).y == box.PositionToCoords(edge).y

    def go_to_line(self, box, target, edge):
        """target içinde edge'in satırına, imlecin yatay yerini koruyarak geçer."""
        x = box.PositionToCoords(box.GetInsertionPoint()).x
        y = target.PositionToCoords(edge).y
        _, cursor = target.HitTestPos(wx.Point(x, y))
        self.focus(self.boxes.index(target), cursor)


if __name__ == "__main__":
    count = int(sys.argv[1]) if len(sys.argv) > 1 else 0
    texts = [f"Blok {n + 1}" for n in range(count)] or ["merhaba", "ğüşıöçİ", "uzun bir metin " * 30, ""]
    app = wx.App()
    frame = wx.Frame(None, title="Editör denemesi", size=(700, 600))
    Editor(frame, texts).focus(0, 0)
    frame.Show()
    app.MainLoop()
