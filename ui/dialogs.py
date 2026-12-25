"""Pencerenin ortak küçük parçaları: açılan menü, soru ve hata kutusu."""
import wx

from ui.theme import DARK as theme
from ui.widgets import FlatButton, ui_font

WIDTH = 280    # soru yazısının en geniş hâli


def show_menu(window, items, position=wx.DefaultPosition):
    """items: (ad, işlev) listesi; None ayırıcıdır, işlevi None olan satır yalnızca yazıdır."""
    menu = wx.Menu()
    for item in items:
        if item is None:
            menu.AppendSeparator()
            continue
        label, action = item
        entry = menu.Append(wx.ID_ANY, label.replace("&", "&&"))
        if action:
            # CallAfter: işlev, menüyü açan düğmeyi silebilir; önce menü kapansın
            menu.Bind(wx.EVT_MENU, lambda event, action=action: wx.CallAfter(action), entry)
        else:
            entry.Enable(False)
    window.PopupMenu(menu, position)
    menu.Destroy()


class MessageBox(wx.Dialog):
    """Başlıksız koyu kutu: üstte yazı, altta alt alta düğmeler. Esc son düğmeyle aynıdır."""

    def __init__(self, parent, message, buttons):
        """buttons: (yazı, kimlik) listesi; ilki mavidir, klavye odağı sondadır."""
        super().__init__(parent, title="Notion Klon", style=wx.BORDER_NONE)
        self.SetBackgroundColour(theme["line"])    # 1 piksellik kenarlık: kenarlarda bu renk görünür
        self.cancel = buttons[-1][1]
        body = wx.Panel(self)
        body.SetBackgroundColour(theme["popup"])
        text = wx.StaticText(body, label=message, style=wx.ALIGN_CENTRE_HORIZONTAL)
        text.SetFont(ui_font())
        text.SetForegroundColour(theme["text"])
        text.Wrap(WIDTH)
        sizer = wx.BoxSizer(wx.VERTICAL)
        sizer.Add(text, 0, wx.ALIGN_CENTRE | wx.ALL, 20)
        for n, (label, id) in enumerate(buttons):
            button = FlatButton(body, label, kind="" if n else "primary", id=id)
            button.color = "text"
            button.set_theme(theme, "popup")
            button.Bind(wx.EVT_BUTTON, lambda event, id=id: self.EndModal(id))
            sizer.Add(button, 0, wx.ALIGN_CENTRE | wx.BOTTOM, 10)
        sizer.SetMinSize((WIDTH + 40, -1))
        body.SetSizer(sizer)
        outer = wx.BoxSizer()
        outer.Add(body, 1, wx.EXPAND | wx.ALL, 1)
        self.SetSizerAndFit(outer)
        self.CentreOnParent()
        self.Bind(wx.EVT_CHAR_HOOK, self.on_key)
        button.SetFocus()

    def on_key(self, event):
        if event.GetKeyCode() == wx.WXK_ESCAPE:
            self.EndModal(self.cancel)
        else:
            event.Skip()


def ask(parent, message, yes):
    """yes: onay düğmesinin yazısı."""
    with MessageBox(parent, message, [(yes, wx.ID_YES), ("Vazgeç", wx.ID_NO)]) as dialog:
        return dialog.ShowModal() == wx.ID_YES


def show_error(parent, message):
    with MessageBox(parent, message, [("Tamam", wx.ID_OK)]) as dialog:
        dialog.ShowModal()
