"""Tek bir bloğun ekrandaki satırı: tutamak, işaret ve metin kutusu."""
from dataclasses import replace

import wx

from core.styles import BOLD, CODE, ITALIC, STRIKE, UNDERLINE, runs
from ui.theme import (BODY_FONT, CODE_FONT, FONT_SIZE, HEADING_FONT, HEADING_SIZES, ICON_FONT,
                      QUOTE_FONT, face)

HANDLE_WIDTH = 22
STRIPE_WIDTH = 3
INDENT_WIDTH = 26    # liste işaretinin genişliği de bu: içerideki blok, üstündekinin yazısıyla hizalanır
MARKER_WIDTHS = {"text": 0, "h1": 0, "h2": 0, "h3": 0, "divider": 0, "code": 12, "quote": 12, "callout": 36}
PADDINGS = {"h1": 8, "h2": 9, "h3": 6, "code": 12, "callout": 12}    # diğer türlerde 3


class TextBox(wx.TextCtrl):
    """İçindeki yazıya göre boyu uzayan metin kutusu."""

    def __init__(self, parent):
        super().__init__(parent, style=wx.TE_MULTILINE | wx.TE_NO_VSCROLL | wx.TE_RICH2 | wx.TE_PROCESS_TAB
                         | wx.TE_AUTO_URL | wx.BORDER_NONE)

    def fit_height(self):
        """Gereken boyu ayarlar; boy değiştiyse True döndürür."""
        first = self.PositionToCoords(0).y
        last = self.PositionToCoords(self.GetLastPosition()).y
        height = last - first + self.GetCharHeight() + 4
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
                part.SetFaceName(face(CODE_FONT))
            if value:
                self.SetStyle(self.to_position(start), self.to_position(end),
                              wx.TextAttr(code_color if value & CODE else color, font=part))


class BlockRow(wx.Panel):
    def __init__(self, parent):
        super().__init__(parent, style=wx.FULL_REPAINT_ON_RESIZE)
        self.shown = None    # ekranda duran bloğun kopyası
        self.look = None     # görünümü belirleyen değerler
        self.painted = False    # kutuya hiç harf biçimi verildi mi?
        self.card = self.stripe = parent.GetBackgroundColour()    # bloğun zemini ve sol kenarındaki şerit
        self.handle = wx.StaticText(self, label="⋮⋮", size=(HANDLE_WIDTH, -1), style=wx.ST_NO_AUTORESIZE)
        self.handle.SetCursor(wx.Cursor(wx.CURSOR_HAND))
        self.handle.Hide()    # yalnızca fare satırın üzerindeyken görünür
        self.marker = wx.StaticText(self, style=wx.ALIGN_CENTRE_HORIZONTAL | wx.ST_NO_AUTORESIZE)
        self.marker.SetFont(wx.Font(wx.FontInfo(FONT_SIZE).FaceName(face(ICON_FONT))))
        self.box = TextBox(self)
        self.line = wx.Panel(self, size=(-1, 1))    # yalnızca ayraçta görünür
        self.line.Hide()
        sizer = wx.BoxSizer(wx.HORIZONTAL)
        self.handle_item = sizer.Add(self.handle, 0, wx.TOP | wx.RESERVE_SPACE_EVEN_IF_HIDDEN)
        self.margin = sizer.Add((STRIPE_WIDTH, 0))    # iç içe bloklarda genişler
        self.marker_item = sizer.Add(self.marker, 0, wx.TOP)
        self.box_item = sizer.Add(self.box, 1, wx.TOP | wx.BOTTOM | wx.RIGHT)
        sizer.Add(self.line, 1, wx.TOP | wx.BOTTOM, 14)
        self.SetSizer(sizer)
        self.Bind(wx.EVT_PAINT, self.on_paint)
        for part in (self, self.handle, self.marker, self.box, self.line):
            part.Bind(wx.EVT_ENTER_WINDOW, self.on_hover)
            part.Bind(wx.EVT_LEAVE_WINDOW, self.on_hover)

    def on_hover(self, event):
        """Fare satırın bir parçasından diğerine geçerken de gelir; bu yüzden asıl yerine bakılır."""
        event.Skip()
        self.handle.Show(self.GetScreenRect().Contains(wx.GetMousePosition()))

    def on_paint(self, event):
        """Yazının arkasındaki zemini ve soldaki şeridi çizer."""
        dc = wx.PaintDC(self)
        width, height = self.GetClientSize()
        left = self.marker.GetPosition().x - STRIPE_WIDTH
        dc.SetPen(wx.TRANSPARENT_PEN)
        dc.SetBrush(wx.Brush(self.card))
        dc.DrawRectangle(left, 2, width - left, height - 4)    # arka arkaya gelen kutular yapışmasın
        dc.SetBrush(wx.Brush(self.stripe))
        dc.DrawRectangle(left, 2, STRIPE_WIDTH, height - 4)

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
        self.box.SetEditable(block.type != "page")
        self.box.SetCursor(wx.Cursor(wx.CURSOR_HAND if block.type == "page" else wx.CURSOR_IBEAM))
        self.box.Show(not divider)
        self.line.Show(divider)
        self.box.SetFont(self.make_font(block, done))
        self.set_spacing(block)

        text = theme["faint"] if done else theme["text"]
        back = theme["code"] if block.type in ("code", "callout") else theme["back"]
        if block.color.endswith("_back"):
            back = theme[block.color]
        elif block.color and not done:
            text = theme[block.color]
        self.card = theme["select"] if selected else back
        self.stripe = {"quote": theme["quote"], "callout": theme["accent"]}.get(block.type, self.card)
        self.SetBackgroundColour(theme["back"])
        self.handle.SetForegroundColour(theme["faint"])
        self.marker.SetForegroundColour(theme["accent"] if text == theme["text"] or done else text)
        self.marker.SetBackgroundColour(self.card)
        self.line.SetBackgroundColour(theme["line"])
        self.box.SetBackgroundColour(self.card)
        self.box.SetForegroundColour(wx.NullColour)    # SetFont harfleri siyaha döndürür; aynı renk yeniden verilince wx yok sayar
        self.box.SetForegroundColour(text)
        self.Refresh()

    def make_font(self, block, done):
        names = {"code": CODE_FONT, "quote": QUOTE_FONT}.get(block.type, BODY_FONT)
        if block.type in HEADING_SIZES:
            names = HEADING_FONT
        return wx.Font(wx.FontInfo(HEADING_SIZES.get(block.type, FONT_SIZE)).FaceName(face(names))
                       .Bold(block.type in HEADING_SIZES).Italic(block.type == "quote").Strikethrough(done))

    def set_spacing(self, block):
        """Türe göre iç boşluklar; tutamak ve işaret yazının ilk satırına ortalanır."""
        padding = PADDINGS.get(block.type, 3)
        self.margin.AssignSpacer(block.indent * INDENT_WIDTH + STRIPE_WIDTH, 0)
        self.marker.SetMinSize((MARKER_WIDTHS.get(block.type, INDENT_WIDTH), -1))
        self.box_item.SetBorder(padding)
        line_height = self.box.GetCharHeight()
        self.handle_item.SetBorder(padding + (line_height - self.handle.GetCharHeight()) // 2)
        self.marker_item.SetBorder(padding + (line_height - self.marker.GetCharHeight()) // 2)

    def set_marker(self, block, number):
        label = {
            "bullet": "•",
            "number": f"{number}.",
            "todo": "☑" if block.checked else "☐",
            "toggle": "▾" if block.open else "▸",
            "callout": "💡",
            "page": "📄",
        }.get(block.type, "")
        if label != self.marker.GetLabel():
            self.marker.SetLabel(label)
