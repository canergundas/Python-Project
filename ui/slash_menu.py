""" "/" yazınca açılan menü: blok türleri ve renkler."""
import wx

from core.links import fold
from ui.theme import (BODY_FONT, COLOR_NAMES, DARK, ICON_FONT, ROW_HEIGHT, UI_SIZE, color_scrollbar, face, icon,
                      icon_font)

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
ICONS = {"text": "T", "h1": "H1", "h2": "H2", "h3": "H3", "bullet": "•", "number": "1.", "todo": "☑", "toggle": "▸",
         "quote": "❝", "callout": "💡", "code": "</>", "divider": "—", "outline": "≡", "goto": "≡"}
LINE_ICONS = {"page": "page", "link": "page", "new_page": "add"}    # ui/theme.py içindeki simgeler
KEYS = {"h1": "#", "h2": "##", "h3": "###", "bullet": "-", "number": "1.", "todo": "[]", "toggle": ">", "quote": '"',
        "code": "```", "divider": "---", "link": "[["}    # sağda görünen, menüsüz yazılışı
SECTIONS = {"type": "Temel bloklar", "color": "Renk", "goto": "Başlıklar", "page": "Sayfalar"}
WIDTH = 324
SECTION_HEIGHT = 30


def find_items(query, items=ITEMS):
    """Türkçe adında ya da kısa adında (h1, todo) query geçenler."""
    query = fold(query)
    return [item for item in items if query in fold(item[0]) or (query and item[2].startswith(query))]


class MenuList(wx.VListBox):
    """Satırlarını kendi çizen liste: solda simge ya da renk örneği, ortada ad, sağda kısayol; bölümlerin başında başlık."""

    def __init__(self, parent):
        super().__init__(parent, size=(WIDTH, 12 * ROW_HEIGHT), style=wx.BORDER_NONE)
        self.items = []
        self.theme = DARK
        self.name_font = wx.Font(wx.FontInfo(UI_SIZE).FaceName(face(BODY_FONT)))
        self.small_font = wx.Font(wx.FontInfo(9).FaceName(face(BODY_FONT)).Weight(500))
        self.symbol_font = wx.Font(wx.FontInfo(UI_SIZE).FaceName(face(ICON_FONT)))

    def set_items(self, items):
        self.items = items
        self.SetItemCount(len(items))
        self.Refresh()

    def section(self, n):
        """Bölüm n. satırda başlıyorsa adı, yoksa boş yazı."""
        names = [SECTIONS.get(item[1], "Sayfalar") for item in self.items[max(0, n - 1):n + 1]]
        return names[-1] if n == 0 or names[0] != names[-1] else ""

    def OnMeasureItem(self, n):
        return ROW_HEIGHT + (SECTION_HEIGHT if self.section(n) else 0)

    def OnDrawBackground(self, dc, rect, n):
        dc.SetPen(wx.TRANSPARENT_PEN)
        dc.SetBrush(wx.Brush(self.theme["popup"]))
        dc.DrawRectangle(rect)
        if self.IsSelected(n):
            dc.SetBrush(wx.Brush(self.theme["line"]))
            dc.DrawRoundedRectangle(rect.x + 4, rect.GetBottom() - ROW_HEIGHT + 1, rect.width - 8, ROW_HEIGHT, 6)

    def OnDrawItem(self, dc, rect, n):
        name, kind, value = self.items[n]
        dc.SetFont(self.small_font)
        dc.SetTextForeground(self.theme["faint"])
        if self.section(n):
            dc.DrawLabel(self.section(n), wx.Rect(rect.x + 14, rect.y + 4, rect.width, SECTION_HEIGHT - 4), wx.ALIGN_CENTRE_VERTICAL)
        row = wx.Rect(rect.x, rect.GetBottom() - ROW_HEIGHT + 1, rect.width, ROW_HEIGHT)
        dc.DrawLabel(KEYS.get(value or kind, ""), wx.Rect(row.x, row.y, row.width - 14, row.height), wx.ALIGN_CENTRE_VERTICAL | wx.ALIGN_RIGHT)

        place = wx.Rect(row.x + 12, row.y + 4, 22, 22)
        color = self.theme["text"]
        if value.endswith("_back"):
            dc.SetBrush(wx.Brush(self.theme[value]))
            dc.SetPen(wx.Pen(self.theme["line"]))
            dc.DrawRoundedRectangle(place, 4)
        elif kind == "color" and value:
            color = self.theme[value]
        dc.SetTextForeground(color)
        if kind in LINE_ICONS:
            dc.SetFont(icon_font())
            dc.DrawLabel(icon(LINE_ICONS[kind]), place, wx.ALIGN_CENTRE)
        else:
            dc.SetFont(self.symbol_font)
            dc.DrawLabel(ICONS.get(value) or ICONS.get(kind, "A"), place, wx.ALIGN_CENTRE)
        dc.SetFont(self.name_font)
        dc.SetTextForeground(self.theme["text"])
        dc.DrawLabel(name, wx.Rect(row.x + 44, row.y, row.width - 100, row.height), wx.ALIGN_CENTRE_VERTICAL)


class SlashMenu(wx.PopupWindow):
    """Klavye odağı metin kutusunda kalır; tuşları menüye editör iletir."""

    def __init__(self, parent, on_pick):
        super().__init__(parent)
        self.on_pick = on_pick
        self.found = []
        self.list = MenuList(self)
        self.list.Bind(wx.EVT_LEFT_DOWN, self.on_click)
        self.inside = wx.Panel(self)
        self.footer = [wx.StaticText(self.inside, label=label) for label in ("Menüyü kapat", "esc")]
        bottom = wx.BoxSizer()
        for label in self.footer:
            label.SetFont(self.list.small_font)
        bottom.Add(self.footer[0], 0, wx.ALL, 10)
        bottom.AddStretchSpacer()
        bottom.Add(self.footer[1], 0, wx.ALL, 10)
        self.inside.SetSizer(bottom)
        sizer = wx.BoxSizer(wx.VERTICAL)      # 1 piksellik kenarlar: arkadaki pencerenin rengi görünür
        sizer.Add(self.list, 0, wx.LEFT | wx.TOP | wx.RIGHT, 1)
        sizer.Add(self.inside, 0, wx.EXPAND | wx.ALL, 1)
        self.SetSizerAndFit(sizer)

    def set_theme(self, theme):
        self.list.theme = theme
        for window in (self.list, self.inside, *self.footer):
            window.SetBackgroundColour(theme["popup"])
            window.SetForegroundColour(theme["faint"])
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
