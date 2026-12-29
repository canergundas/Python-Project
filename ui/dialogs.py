"""Dialogs for questions, errors and text input."""

import wx

from ui.theme import THEME as theme
from ui.theme import px, round_corners
from ui.widgets import FlatButton, ui_font

WIDTH = px(280)  # the widest a question can be


class MessageBox(wx.Dialog):
    """A dark box without a title bar: text on top, buttons below.

    Esc is the same as the last button.
    """

    def __init__(self, parent, message, buttons):
        """buttons: list of (label, id); the first is blue, the last has the keyboard focus."""
        super().__init__(parent, title="Notion Clone", style=wx.BORDER_NONE)
        # A 1-pixel border: this color shows at the edges
        self.SetBackgroundColour(theme["line"])
        self.cancel = buttons[-1][1]
        self.body = body = wx.Panel(self)
        body.SetBackgroundColour(theme["popup"])
        text = wx.StaticText(body, label=message, style=wx.ALIGN_CENTRE_HORIZONTAL)
        text.SetFont(ui_font())
        text.SetForegroundColour(theme["text"])
        text.Wrap(WIDTH)
        sizer = wx.BoxSizer(wx.VERTICAL)
        sizer.Add(text, 0, wx.ALIGN_CENTRE | wx.ALL, px(20))
        for n, (label, button_id) in enumerate(buttons):
            button = FlatButton(body, label, kind="" if n else "primary", button_id=button_id)
            if not n:
                self.ok_button = button
            button.color = "text"
            button.set_theme(theme, "popup")
            button.Bind(wx.EVT_BUTTON, lambda event, button_id=button_id: self.EndModal(button_id))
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
    """A box that asks for text; Enter confirms."""

    def __init__(self, parent, title, value):
        super().__init__(parent, title, [("OK", wx.ID_OK), ("Cancel", wx.ID_CANCEL)])
        frame = wx.Panel(self.body, size=(WIDTH, px(34)))
        frame.SetBackgroundColour(theme["search"])
        self.box = wx.TextCtrl(
            frame,
            value=value,
            pos=(px(8), px(7)),
            size=(WIDTH - px(16), px(22)),
            style=wx.BORDER_NONE | wx.TE_PROCESS_ENTER,
        )
        self.box.SetFont(ui_font())
        self.box.SetBackgroundColour(theme["search"])
        self.box.SetForegroundColour(theme["search_text"])
        self.box.Bind(wx.EVT_TEXT_ENTER, lambda event: self.EndModal(wx.ID_OK))
        self.body.GetSizer().Insert(1, frame, 0, wx.ALIGN_CENTRE | wx.BOTTOM, px(14))
        self.Fit()
        self.CentreOnParent()
        self.box.SelectAll()
        self.box.SetFocus()


class PasswordDialog(MessageBox):
    """A dialog with one or more masked password fields."""

    def __init__(self, parent, title, fields, confirm=False):
        super().__init__(parent, title, [("OK", wx.ID_OK), ("Cancel", wx.ID_CANCEL)])
        self.confirm = confirm
        self.boxes = []
        sizer = self.body.GetSizer()
        index = 1
        for label_text in fields:
            # As wide as the box below it, so the two line up on the left
            label = wx.StaticText(self.body, label=label_text, size=(WIDTH, -1))
            label.SetFont(ui_font(9.5))
            label.SetForegroundColour(theme["faint"])
            sizer.Insert(index, label, 0, wx.ALIGN_CENTRE | wx.BOTTOM, px(4))
            index += 1
            frame = wx.Panel(self.body, size=(WIDTH, px(34)))
            frame.SetBackgroundColour(theme["search"])
            box = wx.TextCtrl(
                frame,
                pos=(px(8), px(7)),
                size=(WIDTH - px(16), px(22)),
                style=wx.BORDER_NONE | wx.TE_PASSWORD | wx.TE_PROCESS_ENTER,
            )
            box.SetFont(ui_font())
            box.SetBackgroundColour(theme["search"])
            box.SetForegroundColour(theme["search_text"])
            self.boxes.append(box)
            sizer.Insert(index, frame, 0, wx.ALIGN_CENTRE | wx.BOTTOM, px(10))
            index += 1

        for n, box in enumerate(self.boxes):
            if n < len(self.boxes) - 1:
                next_box = self.boxes[n + 1]
                box.Bind(wx.EVT_TEXT_ENTER, lambda event, target=next_box: target.SetFocus())
            else:
                box.Bind(wx.EVT_TEXT_ENTER, lambda event: self.submit())

        self.error = wx.StaticText(self.body, label="", style=wx.ALIGN_CENTRE_HORIZONTAL)
        self.error.SetFont(ui_font(9.5))
        self.error.SetForegroundColour(theme["red"])
        self.error.Hide()
        sizer.Insert(index, self.error, 0, wx.ALIGN_CENTRE | wx.BOTTOM, px(10))
        self.ok_button.Bind(wx.EVT_BUTTON, lambda event: self.submit())
        self.Fit()
        self.CentreOnParent()
        self.boxes[0].SetFocus()

    def values(self):
        return [box.GetValue() for box in self.boxes]

    def show_validation_error(self, message, box):
        self.error.SetLabel(message)
        self.error.Show()
        self.Fit()
        self.CentreOnParent()
        box.SelectAll()
        box.SetFocus()

    def submit(self):
        values = self.values()
        for box, value in zip(self.boxes, values):
            if not value:
                self.show_validation_error("Please enter a password.", box)
                return
        if self.confirm and values[-2] != values[-1]:
            self.show_validation_error("Passwords do not match.", self.boxes[-1])
            return
        self.EndModal(wx.ID_OK)


def ask(parent, message, yes):
    """yes: the label of the confirm button."""
    with MessageBox(parent, message, [(yes, wx.ID_YES), ("Cancel", wx.ID_NO)]) as dialog:
        return dialog.ShowModal() == wx.ID_YES


def show_error(parent, message):
    with MessageBox(parent, message, [("OK", wx.ID_OK)]) as dialog:
        dialog.ShowModal()


def ask_text(parent, title, value=""):
    """Returns what was typed, or None if it was cancelled."""
    with TextQuestion(parent, title, value) as dialog:
        return dialog.box.GetValue() if dialog.ShowModal() == wx.ID_OK else None


def ask_new_password(parent, title="Set page password"):
    """Asks for a new password twice; returns it or None if cancelled."""
    with PasswordDialog(parent, title, ["Password", "Confirm password"], confirm=True) as dialog:
        return dialog.values()[0] if dialog.ShowModal() == wx.ID_OK else None


def ask_change_password(parent, title="Change page password"):
    """Asks for the current and new password; returns (old, new) or None if cancelled."""
    fields = ["Current password", "New password", "Confirm password"]
    with PasswordDialog(parent, title, fields, confirm=True) as dialog:
        if dialog.ShowModal() != wx.ID_OK:
            return None
        old_password, new_password, _confirm = dialog.values()
        return old_password, new_password


def ask_password(parent, title="Enter password"):
    """Asks for a single password; returns it or None if cancelled."""
    with PasswordDialog(parent, title, ["Password"], confirm=False) as dialog:
        return dialog.values()[0] if dialog.ShowModal() == wx.ID_OK else None
