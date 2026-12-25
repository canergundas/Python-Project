""" "/" yazınca açılan menü: blok türleri ve renkler."""
import wx

from core.links import fold
from ui.theme import BODY_FONT, COLOR_NAMES, ICON_FONT, LIGHT, color_scrollbar, face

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
ITEMS += [("İçindekiler", "outline", "")]
ITEMS += [("Varsayılan renk", "color", "")]
ITEMS += [(name + " yazı", "color", color) for name, color in COLOR_NAMES]
ITEMS += [(name + " arka plan", "color", color + "_back") for name, color in COLOR_NAMES]
PAGE_ITEMS = [("Yeni alt sayfa", "new_page", ""), ("Sayfa bağlantısı", "link", "")]
ICONS = {"text": "¶", "h1": "H1", "h2": "H2", "h3": "H3", "bullet": "•", "number": "1.", "todo": "☑", "toggle": "▸",
         "quote": "❝", "callout": "💡", "code": "<>", "divider": "—",
         "page": "📄", "new_page": "+", "link": "📄", "outline": "≡", "goto": "≡"}
ROW_HEIGHT = 32



def find_items(query, items=ITEMS):
    """Türkçe adında ya da kısa adında (h1, todo) query geçenler."""
    query = fold(query)
    return [item for item in items if query in fold(item[0]) or (query and item[2].startswith(query))]


class MenuList(wx.VListBox):
    """Satırlarını kendi çizen liste: solda simge ya da renk örneği, sağda ad."""

    def __init__(self, parent):
        super().__init__(parent, size=(230, 8 * ROW_HEIGHT), style=wx.BORDER_NONE)
        self.items = []
        self.theme = LIGHT
        self.name_font = wx.Font(wx.FontInfo(10).FaceName(face(BODY_FONT)))
        self.icon_font = wx.Font(wx.FontInfo(10).FaceName(face(ICON_FONT)).Bold())

    def set_items(self, items):
        self.items = items
        self.SetItemCount(len(items))
        self.Refresh()

    def OnMeasureItem(self, n):
        return ROW_HEIGHT

    def OnDrawBackground(self, dc, rect, n):
        dc.SetPen(wx.TRANSPARENT_PEN)
        dc.SetBrush(wx.Brush(self.theme["hover" if self.IsSelected(n) else "back"]))
        dc.DrawRectangle(rect)

    def OnDrawItem(self, dc, rect, n):
        name, kind, value = self.items[n]
        icon = wx.Rect(rect.x + 8, rect.y + 5, 26, ROW_HEIGHT - 10)
        color = self.theme["accent"] if kind != "color" else self.theme["text"]
        if value.endswith("_back"):
            dc.SetBrush(wx.Brush(self.theme[value]))
            dc.DrawRectangle(icon)
        elif kind == "color" and value:
            color = self.theme[value]
        dc.SetFont(self.icon_font)
        dc.SetTextForeground(color)
        dc.DrawLabel(ICONS.get(value) or ICONS.get(kind, "A"), icon, wx.ALIGN_CENTRE)
        dc.SetFont(self.name_font)
        dc.SetTextForeground(self.theme["text"])
        dc.DrawLabel(name, wx.Rect(rect.x + 46, rect.y, rect.width - 46, rect.height), wx.ALIGN_CENTRE_VERTICAL)


class SlashMenu(wx.PopupWindow):
    """Klavye odağı metin kutusunda kalır; tuşları menüye editör iletir."""

    def __init__(self, parent, on_pick):
        super().__init__(parent)
        self.on_pick = on_pick
        self.found = []
        self.list = MenuList(self)
        self.list.Bind(wx.EVT_LEFT_DOWN, self.on_click)
        sizer = wx.BoxSizer()
        sizer.Add(self.list, 0, wx.ALL, 1)    # 1 piksellik kenarlık: arkadaki pencerenin rengi görünür
        self.SetSizerAndFit(sizer)

    def set_theme(self, theme):
        self.list.theme = theme
        self.list.SetBackgroundColour(theme["back"])
        self.SetBackgroundColour(theme["line"])
        color_scrollbar(self.list, theme)
        self.Refresh()

    def open_below(self, box, find):
        """find(query), gösterilecek (ad, tür, değer) listesini verir."""
        self.find = find
        self.Position(box.ClientToScreen((0, 0)), (0, box.GetSize().height))    # ekrana sığmazsa üste açılır
        self.Show()
        self.filter("")

    def filter(self, query):
        """Bulunanları gösterir; yoksa menüyü kapatır."""
        self.found = self.find(query)
        self.list.set_items(self.found)
        if self.found:
            self.list.SetSelection(0)
        else:
            self.Hide()

    def step(self, amount):
        self.list.SetSelection((self.list.GetSelection() + amount) % len(self.found))

    def on_click(self, event):
        # Odak almayan pencerede EVT_LISTBOX gelmez, tıklanan satırı kendimiz buluruz.
        i = self.list.VirtualHitTest(event.GetPosition().y)
        if i != wx.NOT_FOUND:
            self.list.SetSelection(i)
            self.pick()

    def pick(self):
        name, kind, value = self.found[self.list.GetSelection()]
        self.Hide()
        self.on_pick(kind, value)
