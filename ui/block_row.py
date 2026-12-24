"""Tek bir bloğun ekrandaki satırı: tutamak, işaret ve metin kutusu."""
import wx

FONT_SIZES = {"h1": 20, "h2": 15}    # diğer türler 11 punto


class TextBox(wx.TextCtrl):
    """İçindeki yazıya göre boyu uzayan metin kutusu."""

    def __init__(self, parent):
        super().__init__(parent, style=wx.TE_MULTILINE | wx.TE_NO_VSCROLL | wx.TE_RICH2 | wx.BORDER_NONE)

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

    def set_cursor(self, cursor):
        before = self.GetValue()[:cursor]
        self.SetInsertionPoint(len(before.encode("utf-16-le")) // 2)


class BlockRow(wx.Panel):
    def __init__(self, parent):
        super().__init__(parent)
        self.shown = None    # ekranda duran (tür, yazı, işaret)
        self.theme = None
        self.handle = wx.StaticText(self, label="⋮⋮")
        self.handle.SetCursor(wx.Cursor(wx.CURSOR_HAND))
        self.marker = wx.StaticText(self, size=(28, -1), style=wx.ALIGN_CENTRE_HORIZONTAL | wx.ST_NO_AUTORESIZE)
        self.box = TextBox(self)
        sizer = wx.BoxSizer(wx.HORIZONTAL)
        sizer.Add(self.handle, 0, wx.LEFT | wx.RIGHT, 6)
        sizer.Add(self.marker, 0)
        sizer.Add(self.box, 1)
        self.SetSizer(sizer)

    def show(self, block, theme):
        """Bloğu satıra yazar. Yalnızca değişen kısımlara dokunur."""
        old_type, old_text, old_checked = self.shown or (None, None, None)
        if block.text != old_text:
            self.box.ChangeValue(block.text)    # SetValue'dan farkı: EVT_TEXT göndermez
        if (block.type, block.checked) != (old_type, old_checked) or theme is not self.theme:
            self.set_look(block, theme)
        self.shown = (block.type, block.text, block.checked)
        self.theme = theme

    def set_look(self, block, theme):
        done = block.type == "todo" and block.checked
        font = wx.Font(wx.FontInfo(FONT_SIZES.get(block.type, 11))
                       .FaceName("Consolas" if block.type == "code" else "Segoe UI")
                       .Bold(block.type in FONT_SIZES)
                       .Italic(block.type == "quote")
                       .Strikethrough(done))
        self.box.SetFont(font)
        self.marker.SetFont(wx.Font(wx.FontInfo(11).FaceName("Segoe UI Symbol")))

        self.SetBackgroundColour(theme["back"])
        self.handle.SetForegroundColour(theme["faint"])
        self.marker.SetForegroundColour(theme["accent"] if done else theme["text"])
        self.box.SetBackgroundColour(theme["code"] if block.type == "code" else theme["back"])
        self.box.SetForegroundColour(theme["faint"] if done else theme["text"])
        self.Refresh()

    def set_marker(self, type, checked, number):
        label = {"bullet": "•", "number": f"{number}.", "todo": "☑" if checked else "☐", "quote": "┃"}.get(type, "")
        if label != self.marker.GetLabel():
            self.marker.SetLabel(label)
