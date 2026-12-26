"""Soru, hata ve yazı isteme kutuları."""
import wx

from ui.theme import THEME as theme
from ui.theme import round_corners, px
from ui.widgets import FlatButton, ui_font

WIDTH = px(280)    # soru yazısının en geniş hâli


class MessageBox(wx.Dialog):
    """Başlıksız koyu kutu: üstte yazı, altta alt alta düğmeler. Esc son düğmeyle aynıdır."""

    def __init__(self, parent, message, buttons):
        """buttons: (yazı, kimlik) listesi; ilki mavidir, klavye odağı sondadır."""
        super().__init__(parent, title="Notion Klon", style=wx.BORDER_NONE)
        self.SetBackgroundColour(theme["line"])    # 1 piksellik kenarlık: kenarlarda bu renk görünür
        self.cancel = buttons[-1][1]
        self.body = body = wx.Panel(self)
        body.SetBackgroundColour(theme["popup"])
        text = wx.StaticText(body, label=message, style=wx.ALIGN_CENTRE_HORIZONTAL)
        text.SetFont(ui_font())
        text.SetForegroundColour(theme["text"])
        text.Wrap(WIDTH)
        sizer = wx.BoxSizer(wx.VERTICAL)
        sizer.Add(text, 0, wx.ALIGN_CENTRE | wx.ALL, px(20))
        for n, (label, id) in enumerate(buttons):
            button = FlatButton(body, label, kind="" if n else "primary", id=id)
            button.color = "text"
            button.set_theme(theme, "popup")
            button.Bind(wx.EVT_BUTTON, lambda event, id=id: self.EndModal(id))
            sizer.Add(button, 0, wx.ALIGN_CENTRE | wx.BOTTOM, px(10))
        sizer.SetMinSize((WIDTH + px(40), -1))
        body.SetSizer(sizer)
        outer = wx.BoxSizer()
        outer.Add(body, 1, wx.EXPAND | wx.ALL, 1)
        self.SetSizerAndFit(outer)
        round_corners(self)
        self.CentreOnParent()
        self.Bind(wx.EVT_CHAR_HOOK, self.on_key)
        button.SetFocus()

    def on_key(self, event):
        if event.GetKeyCode() == wx.WXK_ESCAPE:
            self.EndModal(self.cancel)
        else:
            event.Skip()


class TextQuestion(MessageBox):
    """Yazı isteyen kutu; Enter onaylar."""

    def __init__(self, parent, title, value):
        super().__init__(parent, title, [("Tamam", wx.ID_OK), ("Vazgeç", wx.ID_CANCEL)])
        frame = wx.Panel(self.body, size=(WIDTH, px(34)))
        frame.SetBackgroundColour(theme["search"])
        self.box = wx.TextCtrl(frame, value=value, pos=(px(8), px(7)), size=(WIDTH - px(16), px(22)), style=wx.BORDER_NONE | wx.TE_PROCESS_ENTER)
        self.box.SetFont(ui_font())
        self.box.SetBackgroundColour(theme["search"])
        self.box.SetForegroundColour(theme["search_text"])
        self.box.Bind(wx.EVT_TEXT_ENTER, lambda event: self.EndModal(wx.ID_OK))
        self.body.GetSizer().Insert(1, frame, 0, wx.ALIGN_CENTRE | wx.BOTTOM, px(14))
        self.Fit()
        self.CentreOnParent()
        self.box.SelectAll()
        self.box.SetFocus()


def ask(parent, message, yes):
    """yes: onay düğmesinin yazısı."""
    with MessageBox(parent, message, [(yes, wx.ID_YES), ("Vazgeç", wx.ID_NO)]) as dialog:
        return dialog.ShowModal() == wx.ID_YES


def show_error(parent, message):
    with MessageBox(parent, message, [("Tamam", wx.ID_OK)]) as dialog:
        dialog.ShowModal()


def ask_text(parent, title, value=""):
    """Yazılanı, vazgeçilirse None döndürür."""
    with TextQuestion(parent, title, value) as dialog:
        return dialog.box.GetValue() if dialog.ShowModal() == wx.ID_OK else None
