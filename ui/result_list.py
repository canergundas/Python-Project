"""The page list of the Ctrl+K and trash windows, and their shared window shell."""

import wx

from ui.theme import FONT_SIZE, GAP, color_scrollbar, px, round_corners
from ui.theme import THEME as theme
from ui.widgets import draw_icon, draw_round, draw_text, ui_font

LINE = px(36)
BUTTON = px(28)


class ResultList(wx.VListBox):
    """A row: an icon, the page title and a faint note.

    The note is the parent page or the line found. There may be buttons on the right.
    """

    def __init__(self, parent, on_pick, buttons=()):
        """Makes an empty list.

        on_pick(id) is called when a row is clicked. buttons: list of (icon, action(id)), from left
        to right.
        """
        super().__init__(parent, style=wx.BORDER_NONE)
        self.on_pick, self.buttons = on_pick, buttons
        self.pages = []  # (id, title, faint note, icon)
        self.SetBackgroundColour(theme["popup"])
        color_scrollbar(self, theme)
        self.Bind(wx.EVT_MOTION, self.on_motion)
        self.Bind(wx.EVT_LEFT_UP, self.on_click)

    def show_pages(self, pages):
        self.pages = pages
        self.SetItemCount(len(pages))
        self.SetSelection(0 if pages else wx.NOT_FOUND)
        self.Refresh()

    def selected_id(self):
        n = self.GetSelection()
        return self.pages[n][0] if n != wx.NOT_FOUND else None

    def step(self, amount):
        if self.pages:
            self.SetSelection((self.GetSelection() + amount) % len(self.pages))

    def on_motion(self, event):
        n = self.VirtualHitTest(event.GetPosition().y)
        if n != wx.NOT_FOUND and n != self.GetSelection():
            self.SetSelection(n)

    def on_click(self, event):
        n = self.VirtualHitTest(event.GetPosition().y)
        if n == wx.NOT_FOUND:
            return
        i = (event.GetPosition().x - self.buttons_x()) // BUTTON
        action = self.buttons[i][1] if 0 <= i < len(self.buttons) else self.on_pick
        action(self.pages[n][0])

    def buttons_x(self):
        return self.GetClientSize().width - GAP - BUTTON * len(self.buttons)

    def OnMeasureItem(self, n):
        return LINE

    def OnDrawBackground(self, dc, rect, n):
        pass  # OnDrawItem draws the background

    def OnDrawItem(self, dc, rect, n):
        page_id, title, note, icon = self.pages[n]
        box = wx.Rect(rect.x + GAP, rect.y, rect.width - 2 * GAP, rect.height)
        right = box.x + box.width - GAP
        if self.IsSelected(n):
            draw_round(dc, box, px(6), theme["hover"])
            if self.buttons:
                right = self.buttons_x()
            for i, (name, action) in enumerate(self.buttons):
                draw_icon(
                    dc, name, wx.Rect(right + i * BUTTON, box.y, BUTTON, box.height), theme["soft"]
                )
        draw_icon(dc, icon, wx.Rect(box.x + px(6), box.y, px(24), box.height), theme["faint"])
        x = box.x + px(36)
        dc.SetFont(ui_font(weight=500))
        dc.SetTextForeground(theme["text"])
        title = title.strip() or "Untitled"
        draw_text(dc, title, wx.Rect(x, box.y, right - x, box.height))
        x += min(dc.GetTextExtent(title).width, right - x)
        if note and right - x > px(40):
            dc.SetFont(ui_font(9))
            dc.SetTextForeground(theme["faint"])
            draw_text(
                dc, " — " + note.replace("\n", " "), wx.Rect(x, box.y, right - x, box.height)
            )


class SearchPopup(wx.Dialog):
    """A window without a title bar: search box on top, page list below.

    Esc or clicking outside closes it.
    """

    def __init__(self, parent, title, hint, size, buttons=(), font_size=FONT_SIZE):
        super().__init__(parent, title=title, size=size, style=wx.BORDER_NONE)
        # A 1-pixel border: this color shows at the edges
        self.SetBackgroundColour(theme["line"])
        body = wx.Panel(self)
        body.SetBackgroundColour(theme["popup"])
        self.box = wx.TextCtrl(body, style=wx.BORDER_NONE | wx.TE_PROCESS_ENTER)
        self.box.SetFont(ui_font(font_size))
        self.box.SetBackgroundColour(theme["popup"])
        self.box.SetForegroundColour(theme["text"])
        self.box.SetHint(hint)
        line = wx.Panel(body, size=(-1, 1))
        line.SetBackgroundColour(theme["line"])
        self.list = ResultList(body, self.on_row_click, buttons)
        self.message = wx.StaticText(body)
        self.message.SetFont(ui_font())
        self.message.SetForegroundColour(theme["faint"])

        sizer = wx.BoxSizer(wx.VERTICAL)
        sizer.Add(self.box, 0, wx.EXPAND | wx.ALL, px(14))
        sizer.Add(line, 0, wx.EXPAND)
        sizer.Add(self.message, 0, wx.LEFT | wx.TOP, px(16))
        sizer.AddSpacer(GAP)
        sizer.Add(self.list, 1, wx.EXPAND | wx.BOTTOM, GAP)
        body.SetSizer(sizer)
        outer = wx.BoxSizer()
        outer.Add(body, 1, wx.EXPAND | wx.ALL, 1)
        self.SetSizer(outer)
        self.Layout()
        round_corners(self)
        self.box.Bind(wx.EVT_TEXT, lambda event: self.search())
        self.Bind(wx.EVT_CHAR_HOOK, self.on_key)
        self.Bind(wx.EVT_ACTIVATE, self.on_activate)
        self.box.SetFocus()

    def search(self):
        # Written by the subclass: searches for what is in self.box and calls show_pages
        raise NotImplementedError

    def pick(self, page_id):
        raise NotImplementedError

    def on_row_click(self, page_id):
        self.pick(page_id)

    def show_pages(self, pages, message):
        """message: the faint text above the list; hidden if empty."""
        self.list.show_pages(pages)
        self.message.SetLabel(message)
        self.message.Show(bool(message))
        self.message.GetParent().Layout()

    def close(self):
        if self.IsModal():
            self.EndModal(wx.ID_CANCEL)

    def on_activate(self, event):
        event.Skip()
        if not event.GetActive():
            wx.CallAfter(self.close_if_left)

    def close_if_left(self):
        # A question box we opened also makes this window inactive; while it is open, this window
        # is disabled
        if self and self.IsEnabled() and not self.IsActive():
            self.close()

    def on_key(self, event):
        key = event.GetKeyCode()
        if key in (wx.WXK_UP, wx.WXK_DOWN):
            self.list.step(1 if key == wx.WXK_DOWN else -1)
        elif key in (wx.WXK_RETURN, wx.WXK_NUMPAD_ENTER):
            if self.list.selected_id() is not None:
                self.pick(self.list.selected_id())
        elif key == wx.WXK_ESCAPE:
            self.close()
        else:
            event.Skip()
