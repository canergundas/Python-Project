"""The version history window: choose a version on the right, preview it on the left, and restore it."""
import wx

from core.document import Document
from ui.card_list import CardList
from ui.editor import Editor
from ui.theme import GAP, THEME, color_title_bar, px
from ui.widgets import FlatButton, ui_font

LIST_WIDTH = px(240)


class HistoryDialog(wx.Dialog):
    def __init__(self, parent, history, page_id, pages=None):
        """pages: the window given to the editor, so that the preview shows images and link titles."""
        super().__init__(parent, title="Version history", size=(px(1080), px(680)))
        color_title_bar(self)
        self.history = history
        self.versions = history.versions(page_id)
        self.preview = Editor(self, None, pages, readonly=True)
        self.message = wx.StaticText(self, label="No saved versions yet.")
        self.message.SetFont(ui_font())
        self.message.Show(not self.versions)
        self.preview.Show(bool(self.versions))
        self.line = wx.Panel(self, size=(1, -1))
        self.heading = wx.StaticText(self, label="Version history")
        self.heading.SetFont(ui_font(weight=600))
        cards = [(saved.strftime("%Y-%m-%d %H:%M"), []) for _, saved in self.versions]
        self.list = CardList(self, cards, flat=True, back="popup")
        self.list.SetMinSize((LIST_WIDTH, -1))
        self.close = FlatButton(self, "Close", button_id=wx.ID_CANCEL)
        self.restore = FlatButton(self, "Restore", kind="primary", button_id=wx.ID_OK)

        buttons = wx.BoxSizer(wx.HORIZONTAL)
        buttons.AddStretchSpacer()
        buttons.Add(self.close, 0, wx.RIGHT, GAP)
        buttons.Add(self.restore, 0)
        side = wx.BoxSizer(wx.VERTICAL)
        side.Add(self.heading, 0, wx.LEFT | wx.BOTTOM, GAP)
        side.Add(self.list, 1, wx.EXPAND | wx.BOTTOM, GAP)
        side.Add(buttons, 0, wx.EXPAND)
        sizer = wx.BoxSizer(wx.HORIZONTAL)
        sizer.Add(self.preview, 1, wx.EXPAND)
        sizer.Add(self.message, 1, wx.ALL, px(32))
        sizer.Add(self.line, 0, wx.EXPAND)
        sizer.Add(side, 0, wx.EXPAND | wx.ALL, px(12))
        self.SetSizer(sizer)
        self.Layout()

        self.list.Bind(wx.EVT_LISTBOX, self.on_select)
        self.Bind(wx.EVT_CHAR_HOOK, self.on_key)
        if self.versions:
            self.list.SetSelection(0)
            self.show_selected()
        else:
            self.restore.Disable()
        self.set_theme(THEME)
        self.list.SetFocus()

    def set_theme(self, theme):
        for window in (self, self.message, self.heading):
            window.SetBackgroundColour(theme["popup"])
            window.SetForegroundColour(theme["text"])
        self.line.SetBackgroundColour(theme["line"])
        self.list.set_theme(theme)
        self.restore.set_theme(theme, "popup")
        self.close.set_theme(theme, "popup")
        self.preview.set_theme(theme)
        self.Refresh()

    def chosen_blocks(self):
        return self.history.load(self.versions[self.list.GetSelection()][0])

    def show_selected(self):
        self.preview.show(Document(self.chosen_blocks()))

    def on_key(self, event):
        if event.GetKeyCode() == wx.WXK_ESCAPE:    # for Esc, wx looks only for a wx.Button
            self.close.click()
        else:
            event.Skip()

    def on_select(self, event):
        self.show_selected()
        event.Skip()
