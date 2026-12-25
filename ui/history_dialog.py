"""Sürüm geçmişi penceresi: bir sürüm seçilir, önizlenir ve geri dönülebilir."""
import wx

from core.markdown import blocks_to_markdown


class HistoryDialog(wx.Dialog):
    def __init__(self, parent, history, page_id):
        super().__init__(parent, title="Sürüm geçmişi", size=(640, 420))
        self.history = history
        self.versions = history.versions(page_id)
        self.list = wx.ListBox(self, choices=[saved.strftime("%d.%m.%Y %H:%M") for _, saved in self.versions])
        self.preview = wx.TextCtrl(self, style=wx.TE_MULTILINE | wx.TE_READONLY)
        self.restore = wx.Button(self, wx.ID_OK, "Bu sürüme dön")
        close = wx.Button(self, wx.ID_CANCEL, "Kapat")

        body = wx.BoxSizer(wx.HORIZONTAL)
        body.Add(self.list, 1, wx.EXPAND | wx.ALL, 8)
        body.Add(self.preview, 2, wx.EXPAND | wx.ALL, 8)
        buttons = wx.BoxSizer(wx.HORIZONTAL)
        buttons.Add(self.restore, 0, wx.ALL, 8)
        buttons.Add(close, 0, wx.ALL, 8)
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

    def chosen_blocks(self):
        return self.history.load(self.versions[self.list.GetSelection()][0])

    def show_selected(self):
        self.preview.SetValue(blocks_to_markdown(self.chosen_blocks()))

    def on_select(self, event):
        self.show_selected()
        event.Skip()
