"""Tek bir bloğun ekrandaki satırı: tutamak, işaret ve metin kutusu."""
from dataclasses import replace

import wx

from core.styles import BOLD, CODE, ITALIC, STRIKE, UNDERLINE, runs

FONT_SIZES = {"h1": 20, "h2": 16, "h3": 13}    # diğer türler 11 punto
INDENT_WIDTH = 26


class TextBox(wx.TextCtrl):
    """İçindeki yazıya göre boyu uzayan metin kutusu."""

    def __init__(self, parent):
        super().__init__(parent, style=wx.TE_MULTILINE | wx.TE_NO_VSCROLL | wx.TE_RICH2 | wx.TE_PROCESS_TAB
                         | wx.TE_AUTO_URL | wx.BORDER_NONE)

    def fit_height(self):
        """Gereken boyu ayarlar; boy değiştiyse True döndürür."""
        first = self.PositionToCoords(0).y
        last = self.PositionToCoords(self.GetLastPosition()).y
        height = last - first + self.GetCharHeight() + 8
        changed = height != self.GetMinSize().height
        self.SetMinSize((-1, height))
        return changed

    # Windows emojileri iki karakter sayar, Python bir. Aşağıdaki iki fonksiyon arada çeviri yapar.
    def get_selected_range(self):
        start, end = self.GetSelection()
        return len(self.GetRange(0, start)), len(self.GetRange(0, end))

    def to_position(self, cursor):
        return len(self.GetValue()[:cursor].encode("utf-16-le")) // 2

    def set_cursor(self, cursor):
        self.SetInsertionPoint(self.to_position(cursor))

    def paint(self, styles, code_color):
        """Biçimleri harflere uygular; önce hepsini bloğun kendi yazı tipine döndürür."""
        font, color = self.GetFont(), self.GetForegroundColour()
        self.SetStyle(0, self.GetLastPosition(), wx.TextAttr(color, font=font))
        for start, end, value in runs(styles):
            part = wx.Font(font)
            if value & BOLD:
                part.MakeBold()
            if value & ITALIC:
                part.MakeItalic()
            if value & UNDERLINE:
                part.MakeUnderlined()
            if value & STRIKE:
                part.MakeStrikethrough()
            if value & CODE:
                part.SetFaceName("Consolas")
            if value:
                self.SetStyle(self.to_position(start), self.to_position(end),
                              wx.TextAttr(code_color if value & CODE else color, font=part))


class BlockRow(wx.Panel):
    def __init__(self, parent):
        super().__init__(parent)
        self.shown = None    # ekranda duran bloğun kopyası
        self.look = None     # görünümü belirleyen değerler
        self.painted = False    # kutuya hiç harf biçimi verildi mi?
        self.handle = wx.StaticText(self, label="⋮⋮")
        self.handle.SetCursor(wx.Cursor(wx.CURSOR_HAND))
        self.marker = wx.StaticText(self, size=(28, -1), style=wx.ALIGN_CENTRE_HORIZONTAL | wx.ST_NO_AUTORESIZE)
        self.marker.SetFont(wx.Font(wx.FontInfo(11).FaceName("Segoe UI Symbol")))
        self.box = TextBox(self)
        self.line = wx.Panel(self, size=(-1, 1))    # yalnızca ayraçta görünür
        self.line.Hide()
        sizer = wx.BoxSizer(wx.HORIZONTAL)
        sizer.Add(self.handle, 0, wx.LEFT | wx.RIGHT, 6)
        self.margin = sizer.Add((0, 0))             # iç içe bloklarda genişler
        sizer.Add(self.marker, 0)
        sizer.Add(self.box, 1)
        sizer.Add(self.line, 1, wx.TOP | wx.BOTTOM, 10)
        self.SetSizer(sizer)

    def show(self, block, theme, selected):
        """Bloğu satıra yazar. Yalnızca değişen kısımlara dokunur."""
        same_text = self.shown is not None and (block.text, block.styles) == (self.shown.text, self.shown.styles)
        if self.box.GetValue() != block.text:
            self.box.ChangeValue(block.text)    # SetValue'dan farkı: EVT_TEXT göndermez
        look = (block.type, block.checked, block.color, block.indent, theme["back"], selected)
        if look != self.look:
            self.set_look(block, theme, selected)
        if not same_text or look != self.look:
            self.paint(block, theme)
        self.look = look
        self.shown = replace(block)

    def paint(self, block, theme):
        if block.styles or self.painted:    # biçimsiz bloklarda gereksiz iş yapılmaz
            self.box.paint(block.styles, theme["inline"])
            self.painted = True

    def set_look(self, block, theme, selected):
        done = block.type == "todo" and block.checked
        divider = block.type == "divider"
        self.box.Show(not divider)
        self.line.Show(divider)
        self.margin.AssignSpacer(block.indent * INDENT_WIDTH, 0)
        self.box.SetFont(wx.Font(wx.FontInfo(FONT_SIZES.get(block.type, 11))
                                 .FaceName("Consolas" if block.type == "code" else "Segoe UI")
                                 .Bold(block.type in FONT_SIZES)
                                 .Italic(block.type == "quote")
                                 .Strikethrough(done)))

        text = theme["faint"] if done else theme["text"]
        back = theme["code"] if block.type in ("code", "callout") else theme["back"]
        if block.color.endswith("_back"):
            back = theme[block.color]
        elif block.color and not done:
            text = theme[block.color]
        self.SetBackgroundColour(theme["select"] if selected else theme["back"])
        self.handle.SetForegroundColour(theme["faint"])
        self.marker.SetForegroundColour(theme["accent"] if done else text)
        self.line.SetBackgroundColour(theme["faint"])
        self.box.SetBackgroundColour(theme["select"] if selected else back)
        self.box.SetForegroundColour(text)
        self.Refresh()

    def set_marker(self, block, number):
        label = {
            "bullet": "•",
            "number": f"{number}.",
            "todo": "☑" if block.checked else "☐",
            "toggle": "▾" if block.open else "▸",
            "quote": "┃",
            "callout": "💡",
        }.get(block.type, "")
        if label != self.marker.GetLabel():
            self.marker.SetLabel(label)
