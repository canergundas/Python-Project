""" "/" yazınca açılan menü: blok türleri ve renkler."""
import wx

from ui.theme import COLOR_NAMES

TYPES = [
    ("Metin", "text"),
    ("Başlık 1", "h1"),
    ("Başlık 2", "h2"),
    ("Başlık 3", "h3"),
    ("Madde listesi", "bullet"),
    ("Numaralı liste", "number"),
    ("Yapılacak", "todo"),
    ("Açılır liste", "toggle"),
    ("Alıntı", "quote"),
    ("Bilgi kutusu", "callout"),
    ("Kod", "code"),
    ("Ayraç", "divider"),
]
# (görünen ad, ne değişecek, yeni değer)
ITEMS = [(name, "type", type) for name, type in TYPES]
ITEMS += [("Varsayılan renk", "color", "")]
ITEMS += [(name + " yazı", "color", color) for name, color in COLOR_NAMES]
ITEMS += [(name + " arka plan", "color", color + "_back") for name, color in COLOR_NAMES]


class SlashMenu(wx.PopupWindow):
    """Klavye odağı metin kutusunda kalır; tuşları menüye editör iletir."""

    def __init__(self, parent, on_pick):
        super().__init__(parent, wx.BORDER_SIMPLE)
        self.on_pick = on_pick
        self.found = []
        self.list = wx.ListBox(self, size=(190, 240))
        self.list.Bind(wx.EVT_LEFT_DOWN, self.on_click)
        self.Fit()

    def open_below(self, box):
        self.filter("")
        self.Position(box.ClientToScreen((0, 0)), (0, box.GetSize().height))    # ekrana sığmazsa üste açılır
        self.Show()

    def filter(self, query):
        """Türkçe adında ya da kısa adında (h1, todo) query geçenleri gösterir; yoksa menüyü kapatır."""
        query = query.lower()
        self.found = [item for item in ITEMS if query in item[0].lower() or (query and item[2].startswith(query))]
        self.list.Set([item[0] for item in self.found])
        if self.found:
            self.list.SetSelection(0)
        else:
            self.Hide()

    def step(self, amount):
        self.list.SetSelection((self.list.GetSelection() + amount) % len(self.found))

    def on_click(self, event):
        # Odak almayan pencerede EVT_LISTBOX gelmez, tıklanan satırı kendimiz buluruz.
        i = self.list.HitTest(event.GetPosition())
        if i != wx.NOT_FOUND:
            self.list.SetSelection(i)
            self.pick()

    def pick(self):
        name, kind, value = self.found[self.list.GetSelection()]
        self.Hide()
        self.on_pick(kind, value)
