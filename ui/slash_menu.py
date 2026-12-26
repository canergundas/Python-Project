"""The menu that opens when you type "/": block types and colors."""

import wx

from core.links import fold
from ui.menu import GLYPHS, draw_block_icon
from ui.theme import (
    BODY_FONT,
    COLOR_NAMES,
    ROW_HEIGHT,
    THEME,
    UI_SIZE,
    color_scrollbar,
    face,
    px,
    round_corners,
)
from ui.widgets import draw_icon

TYPES = [
    ("Text", "text"),
    ("Heading 1", "h1"),
    ("Heading 2", "h2"),
    ("Heading 3", "h3"),
    ("Bulleted list", "bullet"),
    ("Numbered list", "number"),
    ("To do", "todo"),
    ("Toggle list", "toggle"),
    ("Quote", "quote"),
    ("Callout", "callout"),
    ("Code", "code"),
    ("Divider", "divider"),
]
# (name shown, what changes, new value)
ITEMS = [(name, "type", block_type) for name, block_type in TYPES]
ITEMS += [("Table", "insert", "table"), ("Image", "insert", "image")]
ITEMS += [("Table of contents", "outline", "")]
ITEMS += [("Default color", "color", "")]
ITEMS += [(name + " text", "color", color) for name, color in COLOR_NAMES]
ITEMS += [(name + " background", "color", color + "_back") for name, color in COLOR_NAMES]
PAGE_ITEMS = [("New subpage", "new_page", ""), ("Link to page", "link", "")]
# The icons in ui/theme.py
LINE_ICONS = {
    "page": "page",
    "link": "page",
    "new_page": "add",
    "table": "table",
    "image": "picture",
}
KEYS = {
    "h1": "#",
    "h2": "##",
    "h3": "###",
    "bullet": "-",
    "number": "1.",
    "todo": "[]",
    "toggle": ">",
    "quote": '"',
    # How to type it without the menu, shown on the right
    "code": "```",
    "divider": "---",
    "link": "[[",
}
SECTIONS = {
    "type": "Basic blocks",
    "insert": "Basic blocks",
    "color": "Color",
    "goto": "Headings",
    "page": "Pages",
}
WIDTH = px(324)
SECTION_HEIGHT = px(30)


def find_items(query, items=ITEMS):
    """The items whose name or short name (h1, todo) contains query."""
    query = fold(query)
    return [
        item for item in items if query in fold(item[0]) or (query and item[2].startswith(query))
    ]


class MenuList(wx.VListBox):
    """A list that draws its own rows: icon or color sample, name, shortcut on the right.

    Sections have headings.
    """

    def __init__(self, parent):
        super().__init__(parent, size=(WIDTH, 12 * ROW_HEIGHT), style=wx.BORDER_NONE)
        self.items = []
        self.theme = THEME
        self.name_font = wx.Font(wx.FontInfo(UI_SIZE).FaceName(face(BODY_FONT)))
        self.small_font = wx.Font(wx.FontInfo(9).FaceName(face(BODY_FONT)).Weight(500))

    def set_items(self, items):
        self.items = items
        self.SetItemCount(len(items))
        self.Refresh()

    def section(self, n):
        """The name of the section if it starts at row n, otherwise an empty text."""
        names = [SECTIONS.get(item[1], "Pages") for item in self.items[max(0, n - 1) : n + 1]]
        return names[-1] if n == 0 or names[0] != names[-1] else ""

    def OnMeasureItem(self, n):
        return ROW_HEIGHT + (SECTION_HEIGHT if self.section(n) else 0)

    def OnDrawBackground(self, dc, rect, n):
        dc.SetPen(wx.TRANSPARENT_PEN)
        dc.SetBrush(wx.Brush(self.theme["popup"]))
        dc.DrawRectangle(rect)
        if self.IsSelected(n):
            dc.SetBrush(wx.Brush(self.theme["line"]))
            dc.DrawRoundedRectangle(
                rect.x + px(4),
                rect.GetBottom() - ROW_HEIGHT + 1,
                rect.width - px(8),
                ROW_HEIGHT,
                px(6),
            )

    def OnDrawItem(self, dc, rect, n):
        name, kind, value = self.items[n]
        dc.SetFont(self.small_font)
        dc.SetTextForeground(self.theme["faint"])
        if self.section(n):
            dc.DrawLabel(
                self.section(n),
                wx.Rect(rect.x + px(14), rect.y + px(4), rect.width, SECTION_HEIGHT - px(4)),
                wx.ALIGN_CENTRE_VERTICAL,
            )
        row = wx.Rect(rect.x, rect.GetBottom() - ROW_HEIGHT + 1, rect.width, ROW_HEIGHT)
        dc.DrawLabel(
            KEYS.get(value or kind, ""),
            wx.Rect(row.x, row.y, row.width - px(14), row.height),
            wx.ALIGN_CENTRE_VERTICAL | wx.ALIGN_RIGHT,
        )

        place = wx.Rect(row.x + px(12), row.y + px(4), px(22), px(22))
        if kind in LINE_ICONS or value in LINE_ICONS:
            draw_icon(dc, LINE_ICONS.get(kind) or LINE_ICONS[value], place, self.theme["text"])
        else:
            draw_block_icon(dc, kind if kind in GLYPHS else value, place, self.theme)
        dc.SetFont(self.name_font)
        dc.SetTextForeground(self.theme["text"])
        dc.DrawLabel(
            name,
            wx.Rect(row.x + px(44), row.y, row.width - px(100), row.height),
            wx.ALIGN_CENTRE_VERTICAL,
        )


class SlashMenu(wx.PopupWindow):
    """The keyboard focus stays in the text box; the editor passes the keys to the menu."""

    def __init__(self, parent, on_pick):
        super().__init__(parent)
        self.on_pick = on_pick
        self.found = []
        self.list = MenuList(self)
        self.list.Bind(wx.EVT_LEFT_DOWN, self.on_click)
        self.inside = wx.Panel(self)
        self.footer = [wx.StaticText(self.inside, label=label) for label in ("Close menu", "esc")]
        bottom = wx.BoxSizer()
        for label in self.footer:
            label.SetFont(self.list.small_font)
        bottom.Add(self.footer[0], 0, wx.ALL, px(10))
        bottom.AddStretchSpacer()
        bottom.Add(self.footer[1], 0, wx.ALL, px(10))
        self.inside.SetSizer(bottom)
        sizer = wx.BoxSizer(wx.VERTICAL)  # 1-pixel edges: the color of the window behind shows
        sizer.Add(self.list, 0, wx.LEFT | wx.TOP | wx.RIGHT, 1)
        sizer.Add(self.inside, 0, wx.EXPAND | wx.ALL, 1)
        self.SetSizerAndFit(sizer)
        round_corners(self)

    def set_theme(self, theme):
        self.list.theme = theme
        for window in (self.list, self.inside, *self.footer):
            window.SetBackgroundColour(theme["popup"])
            window.SetForegroundColour(theme["faint"])
        self.SetBackgroundColour(theme["line"])
        color_scrollbar(self.list, theme)
        self.Refresh()

    def open_below(self, box, find):
        """find(query) gives the list of (name, kind, value) to show."""
        self.find = find
        # Opens above if it does not fit on the screen
        self.Position(box.ClientToScreen((0, 0)), (0, box.GetSize().height))
        self.Show()
        self.filter("")

    def filter(self, query):
        """Shows what was found; closes the menu if there is nothing."""
        self.found = self.find(query)
        self.list.set_items(self.found)
        if self.found:
            self.list.SetSelection(0)
        else:
            self.Hide()

    def step(self, amount):
        self.list.SetSelection((self.list.GetSelection() + amount) % len(self.found))

    def on_click(self, event):
        # A window without focus gets no EVT_LISTBOX, so we find the clicked row ourselves.
        i = self.list.VirtualHitTest(event.GetPosition().y)
        if i != wx.NOT_FOUND:
            self.list.SetSelection(i)
            self.pick()

    def pick(self):
        name, kind, value = self.found[self.list.GetSelection()]
        self.Hide()
        self.on_pick(kind, value)
