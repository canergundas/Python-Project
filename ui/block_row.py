"""Tek bir bloğun ekrandaki satırı: tutamak, işaret ve metin kutusu."""
from dataclasses import replace

import wx

from core.page_look import Look
from core.styles import ALL, BOLD, CODE, COLORS, ITALIC, STRIKE, UNDERLINE, runs
from ui.theme import (BODY_FONT, CODE_FONT, FONT_SIZE, HANDLES_WIDTH, HEADING_FONT, HEADING_SIZES, HEADING_WEIGHT,
                      LINE_ICONS, PAGE_FONTS, SMALL, THEME, face, icon, icon_font)
from ui.widgets import draw_emoji

PAGE = "▯"           # simgesi olmayan sayfaya giden bağlantının işareti
SHAPES = "•☐☑▾▸" + PAGE
INDENT_WIDTH = 28    # liste işaretinin genişliği de bu: içerideki blok, üstündekinin yazısıyla hizalanır
EDGE = 4             # zeminin sol kenarı ile işaret arası; kenar çizgisi ve alıntı çubuğu burada görünür
MARKER_WIDTHS = {"text": 0, "h1": 0, "h2": 0, "h3": 0, "divider": 0, "code": 20, "quote": 16, "callout": 44}
PADDINGS = {"text": 6, "h1": 5, "h2": 4, "h3": 4, "code": 20, "callout": 14}    # yazının üstü ve altı; diğerlerinde 4
SPACES = {"h1": 24, "h2": 22, "h3": 16, "code": 4, "callout": 4}    # bloğun üstünde kalan boşluk
HINTS = {"h1": "Başlık 1", "h2": "Başlık 2", "h3": "Başlık 3", "todo": "Yapılacak", "bullet": "Liste", "number": "Liste",
         "toggle": "Açılır liste", "quote": "Boş alıntı", "callout": "Bir şey yazın…"}
TEXT_HINT = "Yazmaya başlayın ya da komutlar için “/” yazın"    # yalnızca imleç o satırdayken


class Marker(wx.Panel):
    """Bloğun solundaki işaret. Her bilgisayarda aynı görünsün diye şekiller çizilir; hangisi olduğunu etiketi söyler."""

    def __init__(self, parent):
        super().__init__(parent)
        self.accent = THEME["accent"]
        self.SetBackgroundStyle(wx.BG_STYLE_PAINT)
        self.Bind(wx.EVT_PAINT, self.on_paint)

    def on_paint(self, event):
        dc = wx.BufferedPaintDC(self)
        dc.SetBackground(wx.Brush(self.GetBackgroundColour()))
        dc.Clear()
        label, color = self.GetLabel(), self.GetForegroundColour()
        width, height = self.GetClientSize()
        if label and label not in SHAPES and not label[0].isdigit():    # emoji: bilgi kutusunun ya da bağlı sayfanın simgesi
            dc.SetTextForeground(color)
            draw_emoji(dc, label, wx.Rect(0, 0, width - 4, height), FONT_SIZE)
            return
        gc = wx.GraphicsContext.Create(dc)
        x, y = width / 2 - 2, height / 2    # yazıya biraz mesafe kalsın
        gc.SetBrush(wx.Brush(color))
        if label == "•":
            gc.DrawEllipse(x - 3, y - 3, 6, 6)
        elif label == "☐":
            gc.SetBrush(wx.TRANSPARENT_BRUSH)
            gc.SetPen(wx.Pen(color, 1))
            gc.DrawRoundedRectangle(x - 8, y - 8, 16, 16, 3)
        elif label == "☑":
            gc.SetBrush(wx.Brush(self.accent))
            gc.DrawRoundedRectangle(x - 8, y - 8, 16, 16, 3)
            gc.SetPen(wx.Pen("white", 2))
            gc.StrokeLines([(x - 4, y), (x - 1, y + 3), (x + 4, y - 4)])
        elif label == "▾":
            gc.DrawLines([(x - 5, y - 3), (x + 5, y - 3), (x, y + 4), (x - 5, y - 3)])
        elif label == "▸":
            gc.DrawLines([(x - 3, y - 5), (x + 4, y), (x - 3, y + 5), (x - 3, y - 5)])
        elif label:
            text = icon("page") if label == PAGE else label
            gc.SetFont(icon_font(FONT_SIZE) if label == PAGE else self.GetFont(), color)
            text_width, text_height = gc.GetTextExtent(text)
            gc.DrawText(text, x - text_width / 2, y - text_height / 2)


class TextBox(wx.TextCtrl):
    """İçindeki yazıya göre boyu uzayan metin kutusu."""

    def __init__(self, parent):
        super().__init__(parent, style=wx.TE_MULTILINE | wx.TE_NO_VSCROLL | wx.TE_RICH2 | wx.TE_PROCESS_TAB
                         | wx.TE_AUTO_URL | wx.BORDER_NONE)
        self.hint_text = ""
        self.hint_always = False    # False: yalnızca imleç kutudayken görünür
        self.hint = wx.StaticText(self, pos=(3, 0))
        self.hint.SetCursor(wx.Cursor(wx.CURSOR_IBEAM))
        self.hint.Bind(wx.EVT_LEFT_DOWN, lambda event: self.SetFocus())
        self.hint.Hide()

    def set_hint(self, text, always, color):
        self.hint_text, self.hint_always = text, always
        self.hint.SetFont(self.GetFont())
        self.hint.SetForegroundColour(color)
        self.hint.SetBackgroundColour(self.GetBackgroundColour())
        self.hint.SetLabel(text)
        self.show_hint(self.HasFocus())

    def show_hint(self, focused):
        """Boş kutuda ne yazılacağını söyleyen soluk yazı."""
        self.hint.Show(bool(self.hint_text) and self.IsEmpty() and (focused or self.hint_always))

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

    def paint(self, styles, theme):
        """Biçimleri harflere uygular; önce hepsini bloğun kendi yazı tipine döndürür."""
        font, color, back = self.GetFont(), self.GetForegroundColour(), self.GetBackgroundColour()
        self.SetStyle(0, self.GetLastPosition(), wx.TextAttr(color, back, font))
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
            letter, behind = (theme["inline"], theme["inline_back"]) if value & CODE else (color, back)
            chosen = COLORS[value // ALL]
            if chosen.endswith("_back"):
                behind = theme[chosen]
            elif chosen:
                letter = theme[chosen]
            if value:
                self.SetStyle(self.to_position(start), self.to_position(end), wx.TextAttr(letter, behind, part))


class BlockRow(wx.Panel):
    def __init__(self, parent):
        super().__init__(parent, style=wx.FULL_REPAINT_ON_RESIZE)
        self.SetBackgroundStyle(wx.BG_STYLE_PAINT)
        self.shown = None    # ekranda duran bloğun kopyası
        self.look = None     # görünümü belirleyen değerler
        self.card = self.edge = self.bar = None    # bloğun zemini, kenar çizgisi ve soldaki alıntı çubuğu
        self.space = 0
        self.plus = self.make_handle(icon("add"), icon_font(9))
        self.handle = self.make_handle("⠿" if face(LINE_ICONS) else "⋮⋮", wx.Font(wx.FontInfo(11)))
        self.marker = Marker(self)
        self.box = TextBox(self)
        self.line = wx.Panel(self, size=(-1, 1))    # yalnızca ayraçta görünür
        self.line.Hide()
        sizer = wx.BoxSizer(wx.HORIZONTAL)
        self.plus_item = sizer.Add(self.plus, 0, wx.TOP | wx.RESERVE_SPACE_EVEN_IF_HIDDEN)
        self.handle_item = sizer.Add(self.handle, 0, wx.TOP | wx.RESERVE_SPACE_EVEN_IF_HIDDEN)
        self.margin = sizer.Add((0, 0))    # iç içe bloklarda genişler
        self.marker_item = sizer.Add(self.marker, 0, wx.TOP)
        self.box_item = sizer.Add(self.box, 1, wx.TOP | wx.BOTTOM | wx.RIGHT)
        sizer.Add(self.line, 1, wx.TOP | wx.BOTTOM, 10)
        outer = wx.BoxSizer(wx.VERTICAL)
        self.space_item = outer.Add((0, 0))
        outer.Add(sizer, 0, wx.EXPAND)
        self.SetSizer(outer)
        self.Bind(wx.EVT_PAINT, self.on_paint)
        for part in (self, self.plus, self.handle, self.marker, self.box, self.box.hint, self.line):
            part.Bind(wx.EVT_ENTER_WINDOW, self.on_hover)
            part.Bind(wx.EVT_LEAVE_WINDOW, self.on_hover)

    def make_handle(self, label, font):
        handle = wx.StaticText(self, label=label, size=(HANDLES_WIDTH // 2, -1),
                               style=wx.ST_NO_AUTORESIZE | wx.ALIGN_CENTRE_HORIZONTAL)
        handle.SetFont(font)
        handle.SetCursor(wx.Cursor(wx.CURSOR_HAND))
        handle.Hide()    # yalnızca fare satırın üzerindeyken görünür
        return handle

    def on_hover(self, event):
        """Fare satırın bir parçasından diğerine geçerken de gelir; bu yüzden asıl yerine bakılır."""
        event.Skip()
        inside = self.GetScreenRect().Contains(wx.GetMousePosition())
        self.plus.Show(inside)
        self.handle.Show(inside)

    def on_paint(self, event):
        """Yazının arkasındaki yuvarlak köşeli zemini ve alıntı çubuğunu çizer."""
        dc = wx.AutoBufferedPaintDC(self)
        dc.SetBackground(wx.Brush(self.GetBackgroundColour()))
        dc.Clear()
        gc = wx.GraphicsContext.Create(dc)
        width, height = self.GetClientSize()
        left, top = self.marker.GetPosition().x - EDGE, self.space
        gc.SetBrush(wx.Brush(self.card))
        gc.SetPen(wx.Pen(self.edge) if self.edge else wx.TRANSPARENT_PEN)
        gc.DrawRoundedRectangle(left, top, width - left - 1, height - top - 1, 10 if self.shown.type in ("code", "callout") else 4)
        if self.bar:
            gc.SetPen(wx.TRANSPARENT_PEN)
            gc.SetBrush(wx.Brush(self.bar))
            gc.DrawRectangle(left, top + 4, 3, height - top - 8)

    def show(self, block, theme, selected, page=Look()):
        """Bloğu satıra yazar. Yalnızca değişen kısımlara dokunur. page: sayfanın yazı tipi ve boyu."""
        same_text = self.shown is not None and (block.text, block.styles) == (self.shown.text, self.shown.styles)
        if self.box.GetValue() != block.text:
            self.box.ChangeValue(block.text)    # SetValue'dan farkı: EVT_TEXT göndermez
        look = (block.type, block.checked, block.color, block.indent, theme["back"], page.font, page.small, selected)
        if look != self.look:
            self.set_look(block, theme, selected, page)
        if not same_text or look != self.look:
            self.paint(block, theme)
        self.look = look
        self.shown = replace(block)

    def paint(self, block, theme):
        self.box.paint(block.styles, theme)
        self.box.show_hint(self.box.HasFocus())

    def set_look(self, block, theme, selected, page):
        done = block.type == "todo" and block.checked
        divider = block.type == "divider"
        self.box.SetEditable(block.type != "page")
        self.box.SetCursor(wx.Cursor(wx.CURSOR_HAND if block.type == "page" else wx.CURSOR_IBEAM))
        self.box.Show(not divider)
        self.line.Show(divider)
        self.box.SetFont(self.make_font(block, done, page))
        self.marker.SetFont(self.make_font(replace(block, type="text"), False, page))    # numaralı listenin sayısı
        self.set_spacing(block)

        text = theme["faint"] if done else theme["text"]
        back = theme["code"] if block.type == "code" else theme["back"]
        if block.color.endswith("_back"):
            back = theme[block.color]
        elif block.color and not done:
            text = theme[block.color]
        self.card = theme["select"] if selected else back
        self.edge = theme["line"] if block.type == "callout" and not block.color.endswith("_back") else None
        self.bar = text if block.type == "quote" else None
        self.SetBackgroundColour(theme["back"])
        self.plus.SetForegroundColour(theme["faint"])
        self.handle.SetForegroundColour(theme["faint"])
        self.marker.accent = theme["accent"]
        self.marker.SetForegroundColour(theme["soft"] if block.type in ("page", "todo") else text)
        self.marker.SetBackgroundColour(self.card)
        self.line.SetBackgroundColour(theme["line"])
        self.box.SetBackgroundColour(self.card)
        self.box.SetForegroundColour(wx.NullColour)    # SetFont harfleri siyaha döndürür; aynı renk yeniden verilince wx yok sayar
        self.box.SetForegroundColour(text)
        self.box.set_hint(TEXT_HINT if block.type == "text" else HINTS.get(block.type, ""), block.type != "text", theme["faint"])
        self.Refresh()

    def make_font(self, block, done, page):
        names = PAGE_FONTS.get(page.font, HEADING_FONT if block.type in HEADING_SIZES else BODY_FONT)
        if block.type == "code":
            names = CODE_FONT
        size = (10.5 if block.type == "code" else HEADING_SIZES.get(block.type, FONT_SIZE)) * (SMALL if page.small else 1)
        weight = HEADING_WEIGHT if block.type in HEADING_SIZES else 500 if block.type == "page" else 400
        return wx.Font(wx.FontInfo(size).FaceName(face(names)).Weight(weight).Strikethrough(done))

    def set_spacing(self, block):
        """Türe göre boşluklar; tutamaklar ve işaret yazının ilk satırına ortalanır."""
        padding = PADDINGS.get(block.type, 4)
        self.space = SPACES.get(block.type, 0)
        self.space_item.AssignSpacer(0, self.space)
        self.margin.AssignSpacer(block.indent * INDENT_WIDTH + EDGE, 0)
        line_height = self.box.GetCharHeight() + 2
        self.marker.SetMinSize((MARKER_WIDTHS.get(block.type, INDENT_WIDTH), line_height))
        self.marker_item.SetBorder(padding)
        self.box_item.SetBorder(padding)
        self.plus_item.SetBorder(padding + (line_height - self.plus.GetCharHeight()) // 2)
        self.handle_item.SetBorder(padding + (line_height - self.handle.GetCharHeight()) // 2)

    def set_marker(self, block, number, page_icon=""):
        """page_icon: bağlantı bloğunda, açtığı sayfanın simgesi."""
        label = {
            "bullet": "•",
            "number": f"{number}.",
            "todo": "☑" if block.checked else "☐",
            "toggle": "▾" if block.open else "▸",
            "callout": "💡",
            "page": page_icon or PAGE,
        }.get(block.type, "")
        if label != self.marker.GetLabel():
            self.marker.SetLabel(label)
            self.marker.Refresh()
