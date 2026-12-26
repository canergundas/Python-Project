"""A menu that we draw.

The color, corners and row height of the Windows menu cannot be made to look like Notion's.
"""

import wx

from core.links import fold
from ui.theme import COLOR_NAMES, GAP, ICON_FONT, UI_SIZE, color_scrollbar, face, px, round_corners
from ui.theme import THEME as theme
from ui.widgets import draw_icon, draw_round, draw_switch, draw_tag, draw_text, ui_font

LINE = px(28)  # height of a row
SEPARATOR = px(9)
NARROWEST, WIDEST = px(200), px(340)
ICON_PLACE = px(28)  # the icon and the space to its right
# The icons of block types that are drawn with letters
GLYPHS = {
    "text": "T",
    "h1": "H1",
    "h2": "H2",
    "h3": "H3",
    "bullet": "•",
    "number": "1.",
    "todo": "☑",
    "toggle": "▸",
    "quote": "❝",
    "callout": "💡",
    "code": "</>",
    "divider": "—",
    "outline": "≡",
    "goto": "≡",
}
COLORS = [color for name, color in COLOR_NAMES]
ENTER = (wx.WXK_RETURN, wx.WXK_NUMPAD_ENTER)


def draw_block_icon(dc, value, rect, theme):
    """value: a block type or color name ("red", "red_back"; empty for the default color)."""
    if value in GLYPHS:
        dc.SetFont(wx.Font(wx.FontInfo(UI_SIZE).FaceName(face(ICON_FONT))))
        dc.SetTextForeground(theme["text"])
        dc.DrawLabel(GLYPHS[value], rect, wx.ALIGN_CENTRE)
        return
    box = wx.Rect(
        rect.x + (rect.width - px(20)) // 2, rect.y + (rect.height - px(20)) // 2, px(20), px(20)
    )
    back = value.endswith("_back")
    draw_round(dc, box, px(4), theme[value if back else "popup"], theme["line"])
    dc.SetFont(ui_font(weight=600))
    dc.SetTextForeground(theme[value if value in COLORS else "text"])
    dc.DrawLabel("A", box, wx.ALIGN_CENTRE)


def flatten(items):
    """One list that also has the rows of the submenus; the menu's search looks in it."""
    for item in items:
        if item and callable(item[1]):
            yield item
        elif item and item[1]:
            yield from flatten(item[1])


class MenuList(wx.VListBox):
    def __init__(self, parent):
        super().__init__(parent, style=wx.BORDER_NONE | wx.WANTS_CHARS)
        self.items = []
        self.SetBackgroundColour(theme["popup"])
        color_scrollbar(self, theme)

    def set_items(self, items):
        self.items = items
        self.SetItemCount(len(items))
        self.SetSelection(wx.NOT_FOUND)
        self.Refresh()

    def best_size(self):
        """The height and width at which all rows fit."""
        dc = wx.ClientDC(self)
        dc.SetFont(ui_font())
        widths = [
            dc.GetTextExtent(item[0].replace("\t", "    ")).width for item in self.items if item
        ]
        height = sum(self.OnMeasureItem(n) for n in range(len(self.items)))
        return min(max(widths, default=0) + ICON_PLACE + px(56), WIDEST), height

    def row_top(self, n):
        return sum(self.OnMeasureItem(i) for i in range(self.GetVisibleRowsBegin(), n))

    def can_pick(self, n):
        return 0 <= n < len(self.items) and self.items[n] and self.items[n][1] is not None

    def step(self, amount):
        """Moves on, skipping lines and rows that cannot be selected."""
        n = self.GetSelection()
        for _ in self.items:
            n = (
                (n + amount) % len(self.items)
                if n != wx.NOT_FOUND
                else (0 if amount > 0 else len(self.items) - 1)
            )
            if self.can_pick(n):
                self.SetSelection(n)
                return

    def OnMeasureItem(self, n):
        return LINE if self.items[n] else SEPARATOR

    def OnDrawBackground(self, dc, rect, n):
        pass  # OnDrawItem draws the background

    def OnDrawItem(self, dc, rect, n):
        if not self.items[n]:
            dc.SetPen(wx.Pen(theme["line"]))
            dc.DrawLine(
                rect.x + px(12),
                rect.y + SEPARATOR // 2,
                rect.x + rect.width - px(12),
                rect.y + SEPARATOR // 2,
            )
            return
        label, action, *icon = self.items[n]
        name, _, note = label.partition("\t")
        if self.IsSelected(n):
            draw_round(
                dc,
                wx.Rect(rect.x + px(4), rect.y, rect.width - px(8), rect.height),
                px(6),
                theme["hover"],
            )
        row = wx.Rect(rect.x + px(10), rect.y, rect.width - px(22), rect.height)
        # ("tag", color): the name is written as a colored tag
        tag = icon and icon[0][0] == "tag"
        if icon and not tag:
            place = wx.Rect(row.x, row.y, px(20), row.height)
            if isinstance(icon[0], tuple):  # ("block", type or color)
                draw_block_icon(dc, icon[0][1], place, theme)
            else:
                draw_icon(dc, icon[0], place, theme["text"])
            row = wx.Rect(row.x + ICON_PLACE, row.y, row.width - ICON_PLACE, row.height)
        if note in ("on", "off"):
            draw_switch(dc, row.x + row.width - px(26), row.y + px(7), note == "on", theme)
        elif note == "✓":  # the interface font does not have this letter
            draw_icon(
                dc,
                "check",
                wx.Rect(row.x + row.width - px(14), row.y, px(16), row.height),
                theme["text"],
                9,
            )
        elif isinstance(action, list):
            draw_icon(
                dc,
                "right",
                wx.Rect(row.x + row.width - px(12), row.y, px(14), row.height),
                theme["faint"],
                8,
            )
        else:
            dc.SetFont(ui_font(9))
            dc.SetTextForeground(theme["faint"])
            draw_text(dc, note, row, wx.ALIGN_RIGHT)
        dc.SetFont(ui_font() if action is not None else ui_font(9))
        dc.SetTextForeground(theme["text" if action is not None else "faint"])
        place = wx.Rect(row.x, row.y, row.width - px(16), row.height)
        if tag:
            draw_tag(dc, name, place, theme[icon[0][1]], theme["text"])
        else:
            draw_text(dc, name, place)


class Menu(wx.Frame):
    """items: list of (name, action, icon); the icon is optional.

    None is a separator line. A list instead of an action opens a submenu, None makes the row plain
    text. The part of the name after "\\t" is faint and on the right; "on" or "off" there draws a
    switch, "✓" a check mark.
    """

    def __init__(self, parent, items, opener=None, search=False):
        """opener: the menu that opens this one as a submenu."""
        super().__init__(
            parent, style=wx.BORDER_NONE | wx.FRAME_FLOAT_ON_PARENT | wx.FRAME_NO_TASKBAR
        )
        self.items, self.opener = items, opener
        self.submenu = None
        self.closed = False
        # A 1-pixel border: this color shows at the edges
        self.SetBackgroundColour(theme["line"])
        body = wx.Panel(self)
        body.SetBackgroundColour(theme["popup"])
        sizer = wx.BoxSizer(wx.VERTICAL)
        self.box = None
        if search:
            self.box = wx.TextCtrl(body, style=wx.BORDER_NONE | wx.TE_PROCESS_ENTER)
            self.box.SetFont(ui_font())
            self.box.SetBackgroundColour(theme["popup"])
            self.box.SetForegroundColour(theme["text"])
            self.box.SetHint("Search commands…")
            self.box.Bind(wx.EVT_TEXT, lambda event: self.search())
            sizer.Add(self.box, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.TOP, px(12))
        self.list = MenuList(body)
        self.list.set_items(items)
        sizer.Add(self.list, 1, wx.EXPAND | wx.TOP | wx.BOTTOM, px(5))
        body.SetSizer(sizer)
        outer = wx.BoxSizer()
        outer.Add(body, 1, wx.EXPAND | wx.ALL, 1)
        self.SetSizer(outer)
        width, height = self.list.best_size()
        self.SetSize(
            (
                max(width, NARROWEST),
                height + px(12) + (self.box.GetBestSize().height + px(12) if search else 0),
            )
        )
        self.Layout()
        round_corners(self)
        self.list.Bind(wx.EVT_MOTION, self.on_motion)
        self.list.Bind(wx.EVT_LEFT_UP, self.on_click)
        self.Bind(wx.EVT_CHAR_HOOK, self.on_key)
        self.Bind(wx.EVT_ACTIVATE, self.on_activate)

    def open(self, point, activate=True):
        """Puts the top left corner at point; moves if it does not fit on the screen."""
        display = wx.Display.GetFromPoint(point)
        area = wx.Display(max(display, 0)).GetClientArea()
        width, height = self.GetSize().width, min(self.GetSize().height, area.height - 2 * GAP)
        # A submenu that does not fit on the screen opens to the left of its parent
        if point.x + width > area.right:
            left = self.opener.GetPosition().x - width if self.opener else area.right - width
            point = wx.Point(max(left, area.x), point.y)
        self.SetSize(point.x, max(min(point.y, area.bottom - height), area.y), width, height)
        if activate:
            self.Show()
            (self.box or self.list).SetFocus()
        else:
            self.ShowWithoutActivating()

    # --- Closing ---

    def close(self):
        """Closes this menu and its submenus."""
        if self.closed:
            return
        self.closed = True
        if self.submenu:
            self.submenu.close()
        if self.opener:
            self.opener.submenu = None
        self.Hide()
        wx.CallAfter(self.Destroy)  # it may be inside its own event right now

    def root(self):
        return self.opener.root() if self.opener else self

    def has_focus(self):
        return self.IsActive() or bool(self.submenu and self.submenu.has_focus())

    def on_activate(self, event):
        event.Skip()
        if not event.GetActive():
            wx.CallAfter(self.close_if_left)

    def close_if_left(self):
        """Clicking outside closes them all.

        Moving from a menu to its submenu is not going outside.
        """
        if self and not self.root().has_focus():
            self.root().close()

    # --- Choosing ---

    def search(self):
        query = fold(self.box.GetValue().strip())
        found = [item for item in flatten(self.items) if query in fold(item[0])]
        if self.submenu:
            self.submenu.close()
        self.list.set_items((found or [("No results", None)]) if query else self.items)
        if query:
            self.list.step(1)

    def pick(self, activate=True):
        n = self.list.GetSelection()
        if not self.list.can_pick(n):
            return
        action = self.list.items[n][1]
        if callable(action):
            self.root().close()
            # The action may delete the button that opened the menu, so the menu closes first
            wx.CallAfter(action)
        elif not self.submenu:
            self.submenu = Menu(self, action, self)
            corner = self.ClientToScreen(
                (
                    self.GetSize().width - px(4),
                    self.list.GetPosition().y + self.list.row_top(n) - px(4),
                )
            )
            self.submenu.open(corner, activate)
            if activate:
                self.submenu.list.step(1)

    def on_motion(self, event):
        n = self.list.VirtualHitTest(event.GetPosition().y)
        if n == self.list.GetSelection() or not self.list.can_pick(n):
            return
        self.list.SetSelection(n)
        if self.submenu:
            self.submenu.close()
        if isinstance(self.list.items[n][1], list):
            self.pick(activate=False)  # the keyboard stays in this menu

    def on_click(self, event):
        self.list.SetSelection(self.list.VirtualHitTest(event.GetPosition().y))
        self.pick()

    def on_key(self, event):
        key, n = event.GetKeyCode(), self.list.GetSelection()
        if key in (wx.WXK_UP, wx.WXK_DOWN):
            if self.submenu:
                self.submenu.close()
            self.list.step(1 if key == wx.WXK_DOWN else -1)
        elif key in ENTER or (
            key == wx.WXK_RIGHT
            and self.list.can_pick(n)
            and isinstance(self.list.items[n][1], list)
        ):
            if self.submenu:  # it was opened with the mouse; the keyboard moves there
                self.submenu.close()
            self.pick()
        elif key == wx.WXK_ESCAPE or (key == wx.WXK_LEFT and self.opener):
            self.close()
        else:
            event.Skip()


def show_menu(window, items, point=None, search=False):
    """point: the corner of the menu on the screen; the mouse position if not given."""
    menu = Menu(window.GetTopLevelParent(), items, search=search)
    menu.open(wx.GetMousePosition() if point is None else point)
