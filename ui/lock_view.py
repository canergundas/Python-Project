"""Screen shown in place of a locked page until its password is entered."""

import wx

from ui.theme import GAP, px
from ui.theme import THEME as theme
from ui.widgets import FlatButton, draw_icon, ui_font

BOX_WIDTH = px(280)


class _LockBadge(wx.Panel):
    """The centered lock icon above the title."""

    def __init__(self, parent):
        super().__init__(parent, size=(px(48), px(48)))
        self.SetBackgroundStyle(wx.BG_STYLE_PAINT)
        self.Bind(wx.EVT_PAINT, self.on_paint)

    def on_paint(self, event):
        dc = wx.AutoBufferedPaintDC(self)
        dc.SetBackground(wx.Brush(theme["back"]))
        dc.Clear()
        draw_icon(dc, "lock", self.GetClientRect(), theme["faint"], 26)


class LockView(wx.Panel):
    def __init__(self, parent, on_unlock):
        """on_unlock(password) is called when the user submits the password."""
        super().__init__(parent)
        self.on_unlock = on_unlock
        self.SetBackgroundColour(theme["back"])

        badge = _LockBadge(self)
        self.title = wx.StaticText(self, label="", style=wx.ALIGN_CENTRE_HORIZONTAL)
        self.title.SetFont(ui_font(18, 600))
        self.title.SetForegroundColour(theme["text"])

        self.subtitle = wx.StaticText(self, label="", style=wx.ALIGN_CENTRE_HORIZONTAL)
        self.subtitle.SetFont(ui_font())
        self.subtitle.SetForegroundColour(theme["faint"])

        frame = wx.Panel(self, size=(BOX_WIDTH, px(36)))
        frame.SetBackgroundColour(theme["search"])
        self.box = wx.TextCtrl(
            frame,
            pos=(px(10), px(8)),
            size=(BOX_WIDTH - px(20), px(22)),
            style=wx.BORDER_NONE | wx.TE_PASSWORD | wx.TE_PROCESS_ENTER,
        )
        self.box.SetFont(ui_font())
        self.box.SetBackgroundColour(theme["search"])
        self.box.SetForegroundColour(theme["search_text"])
        self.box.SetHint("Password")
        self.box.Bind(wx.EVT_TEXT_ENTER, lambda event: self.submit())

        self.error = wx.StaticText(self, label="", style=wx.ALIGN_CENTRE_HORIZONTAL)
        self.error.SetFont(ui_font(9.5))
        self.error.SetForegroundColour(theme["red"])
        self.error.Hide()

        self.button = FlatButton(self, "Unlock", "unlock", kind="primary")
        self.button.Bind(wx.EVT_BUTTON, lambda event: self.submit())

        sizer = wx.BoxSizer(wx.VERTICAL)
        sizer.AddStretchSpacer()
        sizer.Add(badge, 0, wx.ALIGN_CENTRE | wx.BOTTOM, GAP)
        sizer.Add(self.title, 0, wx.ALIGN_CENTRE | wx.BOTTOM, px(6))
        sizer.Add(self.subtitle, 0, wx.ALIGN_CENTRE | wx.BOTTOM, px(20))
        sizer.Add(frame, 0, wx.ALIGN_CENTRE | wx.BOTTOM, px(10))
        sizer.Add(self.error, 0, wx.ALIGN_CENTRE | wx.BOTTOM, px(10))
        sizer.Add(self.button, 0, wx.ALIGN_CENTRE)
        sizer.AddStretchSpacer()
        self.SetSizer(sizer)

    def show_page(self, title, lock_title=None):
        """Shows the locked page info and clears the password box."""
        self.title.SetLabel(title.strip() or "Untitled")
        if lock_title is not None:
            owner = lock_title.strip() or "Untitled"
            self.subtitle.SetLabel(f"This page is protected by '{owner}' password")
        else:
            self.subtitle.SetLabel("This page is protected with a password")
        self.box.ChangeValue("")
        self.error.SetLabel("")
        self.error.Hide()
        self.Layout()
        self.box.SetFocus()

    def set_error(self, message):
        self.error.SetLabel(message)
        self.error.Show(bool(message))
        self.Layout()
        self.box.SelectAll()
        self.box.SetFocus()

    def focus_box(self):
        self.box.SetFocus()

    def submit(self):
        self.on_unlock(self.box.GetValue())
