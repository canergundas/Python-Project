"""Sürüm geçmişi penceresi: sağdan bir sürüm seçilir, solda önizlenir ve geri dönülebilir."""
import ctypes

import wx

from core.markdown import blocks_to_markdown
from ui.card_list import CardList
from ui.theme import GAP, THEME, color_scrollbar, color_title_bar
from ui.widgets import FlatButton, ui_font

LIST_WIDTH = 240


class HistoryDialog(wx.Dialog):
    def __init__(self, parent, history, page_id):
        super().__init__(parent, title="Sürüm geçmişi", size=(860, 560))
        color_title_bar(self)
        self.history = history
        self.versions = history.versions(page_id)
        self.preview = wx.TextCtrl(self, style=wx.TE_MULTILINE | wx.TE_READONLY | wx.BORDER_NONE)
        self.preview.SetFont(ui_font(12))
        self.line = wx.Panel(self, size=(1, -1))
        self.heading = wx.StaticText(self, label="Sürüm geçmişi")
        self.heading.SetFont(ui_font(weight=600))
        cards = [(saved.strftime("%d.%m.%Y %H:%M"), []) for _, saved in self.versions]
        self.list = CardList(self, cards, flat=True, icon="", back="popup")
        self.list.SetMinSize((LIST_WIDTH, -1))
        self.close = FlatButton(self, "Kapat", id=wx.ID_CANCEL)
        self.restore = FlatButton(self, "Geri yükle", kind="primary", id=wx.ID_OK)

        buttons = wx.BoxSizer(wx.HORIZONTAL)
        buttons.AddStretchSpacer()
        buttons.Add(self.close, 0, wx.RIGHT, GAP)
        buttons.Add(self.restore, 0)
        side = wx.BoxSizer(wx.VERTICAL)
        side.Add(self.heading, 0, wx.LEFT | wx.BOTTOM, GAP)
        side.Add(self.list, 1, wx.EXPAND | wx.BOTTOM, GAP)
        side.Add(buttons, 0, wx.EXPAND)
        sizer = wx.BoxSizer(wx.HORIZONTAL)
        sizer.Add(self.preview, 1, wx.EXPAND | wx.ALL, 32)
        sizer.Add(self.line, 0, wx.EXPAND)
        sizer.Add(side, 0, wx.EXPAND | wx.ALL, 12)
        self.SetSizer(sizer)
        self.Layout()    # önizlemenin boyu, çubuk gerekip gerekmediğini belirler

        self.list.Bind(wx.EVT_LISTBOX, self.on_select)
        self.Bind(wx.EVT_CHAR_HOOK, self.on_key)
        if self.versions:
            self.list.SetSelection(0)
            self.show_selected()
        else:
            self.show_text("Henüz kayıtlı sürüm yok.")
            self.restore.Disable()
        self.set_theme(THEME)
        self.list.SetFocus()

    def set_theme(self, theme):
        for window in (self, self.preview, self.heading):
            window.SetBackgroundColour(theme["popup"])
            window.SetForegroundColour(theme["text"])
        self.line.SetBackgroundColour(theme["line"])
        self.list.set_theme(theme)
        self.restore.set_theme(theme, "popup")
        self.close.set_theme(theme, "popup")
        color_scrollbar(self.preview, theme)
        self.Refresh()

    def chosen_blocks(self):
        return self.history.load(self.versions[self.list.GetSelection()][0])

    def show_selected(self):
        self.show_text(blocks_to_markdown(self.chosen_blocks()))

    def show_text(self, text):
        """Kaydırma çubuğu yalnızca yazı sığmayınca görünür (Windows onu hep gösterir)."""
        self.preview.SetValue(text)
        height = self.preview.GetNumberOfLines() * self.preview.GetCharHeight()
        ctypes.windll.user32.ShowScrollBar(ctypes.c_void_p(self.preview.GetHandle()), 1, height > self.preview.GetSize().height)

    def on_key(self, event):
        if event.GetKeyCode() == wx.WXK_ESCAPE:    # wx, Esc için yalnızca wx.Button arar
            self.close.click()
        else:
            event.Skip()

    def on_select(self, event):
        self.show_selected()
        event.Skip()
