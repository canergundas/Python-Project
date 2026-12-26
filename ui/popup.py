"""The shared shell of small popups with a text box on top (icon and date pickers)."""

import wx

from ui.theme import THEME as theme
from ui.theme import round_corners
from ui.widgets import FlatButton, ui_font


class Popup(wx.Frame):
    """Closes on Esc or a click outside. A subclass fills body and calls finish(size)."""

    def __init__(self, parent, hint):
        super().__init__(
            parent, style=wx.BORDER_NONE | wx.FRAME_FLOAT_ON_PARENT | wx.FRAME_NO_TASKBAR
        )
        self.closed = False
        self.SetBackgroundColour(theme["line"])  # 1-pixel border
        self.body = wx.Panel(self)
        self.body.SetBackgroundColour(theme["popup"])
        self.box = wx.TextCtrl(self.body, style=wx.BORDER_NONE | wx.TE_PROCESS_ENTER)
        self.box.SetFont(ui_font())
        self.box.SetBackgroundColour(theme["popup"])
        self.box.SetForegroundColour(theme["text"])
        self.box.SetHint(hint)
        self.Bind(wx.EVT_CHAR_HOOK, self.on_char)
        self.Bind(wx.EVT_ACTIVATE, self.on_activate)

    def finish(self, size):
        outer = wx.BoxSizer()
        outer.Add(self.body, 1, wx.EXPAND | wx.ALL, 1)
        self.SetSizer(outer)
        self.SetSize(size)
        self.Layout()
        round_corners(self)

    def button(self, label, action, icon=""):
        button = FlatButton(self.body, label, icon)
        button.set_theme(theme, "popup")
        button.Bind(wx.EVT_BUTTON, lambda event: action())
        return button

    def open(self, point):
        """point: its corner on the screen; the window moves to fit on the screen."""
        area = wx.Display(max(wx.Display.GetFromPoint(point), 0)).GetClientArea()
        width, height = self.GetSize()
        self.SetPosition(
            (
                max(min(point.x, area.right - width), area.x),
                max(min(point.y, area.bottom - height), area.y),
            )
        )
        self.Show()
        self.box.SetFocus()

    def close(self):
        if not self.closed:
            self.closed = True
            self.Hide()
            wx.CallAfter(self.Destroy)  # it may be inside its own event right now

    def on_activate(self, event):
        event.Skip()
        if not event.GetActive():  # clicked outside
            wx.CallAfter(lambda: self and self.close())

    def on_char(self, event):
        if event.GetKeyCode() == wx.WXK_ESCAPE:
            self.close()
        elif not self.on_key(event.GetKeyCode()):
            event.Skip()

    def on_key(self, key):
        """A subclass returns True for a key it has handled."""
        return False
