"""Boş blokta "/" yazınca açılan blok türü menüsü."""
import wx

TYPES = [
    ("Metin", "text"),
    ("Başlık 1", "h1"),
    ("Başlık 2", "h2"),
    ("Madde listesi", "bullet"),
    ("Numaralı liste", "number"),
    ("Yapılacak", "todo"),
    ("Alıntı", "quote"),
    ("Kod", "code"),
]


class SlashMenu(wx.PopupWindow):
    """Klavye odağı metin kutusunda kalır; tuşları menüye editör iletir."""

    def __init__(self, parent, on_pick):
        super().__init__(parent, wx.BORDER_SIMPLE)
        self.on_pick = on_pick
        self.types = []
        self.list = wx.ListBox(self, size=(170, 165))
        self.list.Bind(wx.EVT_LEFT_DOWN, self.on_click)
        self.Fit()

    def open_below(self, box):
        self.filter("")
        self.SetPosition(box.ClientToScreen((0, box.GetSize().height)))
        self.Show()

    def filter(self, query):
        """Adında query geçen türleri gösterir; hiçbiri yoksa menüyü kapatır."""
        found = [(name, type) for name, type in TYPES if query.lower() in name.lower()]
        self.types = [type for name, type in found]
        self.list.Set([name for name, type in found])
        if found:
            self.list.SetSelection(0)
        else:
            self.Hide()

    def step(self, amount):
        self.list.SetSelection((self.list.GetSelection() + amount) % len(self.types))

    def on_click(self, event):
        # Odak almayan pencerede EVT_LISTBOX gelmez, tıklanan satırı kendimiz buluruz.
        i = self.list.HitTest(event.GetPosition())
        if i != wx.NOT_FOUND:
            self.list.SetSelection(i)
            self.pick()

    def pick(self):
        type = self.types[self.list.GetSelection()]
        self.Hide()
        self.on_pick(type)
