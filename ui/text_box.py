"""İçindeki yazıya göre uzayan metin kutusu: blokların, sayfa adının ve tablo hücrelerinin yazısı burada durur."""
from functools import cached_property

import wx

from core.styles import ALL, BOLD, CODE, COLORS, ITALIC, STRIKE, UNDERLINE, runs
from ui.theme import CODE_FONT, face


class TextBox(wx.TextCtrl):
    """İçindeki yazıya göre boyu uzayan metin kutusu."""

    def __init__(self, parent):
        super().__init__(parent, style=wx.TE_MULTILINE | wx.TE_NO_VSCROLL | wx.TE_RICH2 | wx.TE_PROCESS_TAB
                         | wx.TE_AUTO_URL | wx.BORDER_NONE)
        self.hint_text = ""
        self.hint_always = False    # False: yalnızca imleç kutudayken görünür
        self.hint_color = None

    @cached_property
    def hint(self):
        """Soluk yazı. İlk kullanıldığında kurulur: kutuların çoğu dolu, 200 kutuya 200 pencere daha eklenmesin."""
        hint = wx.StaticText(self, pos=(3, 0))
        hint.SetCursor(wx.Cursor(wx.CURSOR_IBEAM))
        hint.Bind(wx.EVT_LEFT_DOWN, lambda event: self.SetFocus())
        hint.Hide()
        return hint

    def set_hint(self, text, always, color):
        self.hint_text, self.hint_always, self.hint_color = text, always, color
        self.show_hint(self.HasFocus())

    def show_hint(self, focused):
        """Boş kutuda ne yazılacağını söyleyen soluk yazı."""
        if self.hint_text and self.IsEmpty() and (focused or self.hint_always):
            self.hint.SetFont(self.GetFont())
            self.hint.SetForegroundColour(self.hint_color)
            self.hint.SetBackgroundColour(self.GetBackgroundColour())
            self.hint.SetLabel(self.hint_text)
            self.hint.Show()
        elif "hint" in vars(self):    # kurulmuşsa
            self.hint.Hide()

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


def is_altgr(event):
    """Türkçe klavyede @ # { € AltGr ile yazılır; Windows bunu Ctrl+Alt sayar, wx bazen yalnızca Ctrl bildirir."""
    return event.ControlDown() and (event.AltDown() or wx.GetKeyState(wx.WXK_ALT))
