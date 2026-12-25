"""Sürüm geçmişi penceresi: bir sürüm seçilir, önizlenir ve geri dönülebilir."""
import wx

from core.markdown import blocks_to_markdown
from ui.card_list import CardList
from ui.theme import BODY_FONT, GAP, LIGHT, color_scrollbar, face


class HistoryDialog(wx.Dialog):
    def __init__(self, parent, history, page_id):
        super().__init__(parent, title="Sürüm geçmişi", size=(640, 420))
        self.SetFont(wx.Font(wx.FontInfo(10).FaceName(face(BODY_FONT))))
        self.history = history
        self.versions = history.versions(page_id)
        self.list = CardList(self, [(saved.strftime("%d.%m.%Y %H:%M"), []) for _, saved in self.versions])
        self.preview = wx.TextCtrl(self, style=wx.TE_MULTILINE | wx.TE_READONLY | wx.BORDER_NONE)
        self.restore = wx.Button(self, wx.ID_OK, "Bu sürüme dön", size=(130, 30), style=wx.BORDER_NONE)
        self.close = wx.Button(self, wx.ID_CANCEL, "Kapat", size=(90, 30), style=wx.BORDER_NONE)

        body = wx.BoxSizer(wx.HORIZONTAL)
        body.Add(self.list, 1, wx.EXPAND | wx.ALL, GAP)
        body.Add(self.preview, 2, wx.EXPAND | wx.ALL, GAP)
        buttons = wx.BoxSizer(wx.HORIZONTAL)
        buttons.Add(self.restore, 0, wx.ALL, GAP)
        buttons.Add(self.close, 0, wx.ALL, GAP)
        sizer = wx.BoxSizer(wx.VERTICAL)
        sizer.Add(body, 1, wx.EXPAND)
        sizer.Add(buttons, 0, wx.ALIGN_RIGHT)
        self.SetSizer(sizer)

        self.list.Bind(wx.EVT_LISTBOX, self.on_select)
        if self.versions:
            self.list.SetSelection(0)
            self.show_selected()
        else:
            self.preview.SetValue("Henüz kayıtlı sürüm yok.")
            self.restore.Disable()
        self.set_theme(LIGHT)

    def set_theme(self, theme):
        self.SetBackgroundColour(theme["back"])
        self.list.set_theme(theme)
        self.preview.SetBackgroundColour(theme["back"])
        self.preview.SetForegroundColour(theme["text"])
        color_scrollbar(self.preview, theme)
        for button in (self.restore, self.close):
            button.SetBackgroundColour(theme["button"])
            button.SetForegroundColour(theme["button_text"])
        self.Refresh()

    def chosen_blocks(self):
        return self.history.load(self.versions[self.list.GetSelection()][0])

    def show_selected(self):
        self.preview.SetValue(blocks_to_markdown(self.chosen_blocks()))

    def on_select(self, event):
        self.show_selected()
        event.Skip()
