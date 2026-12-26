"""One block on the screen: its handle, marker and text box."""

from dataclasses import replace
from functools import cached_property

import wx

from core.markdown import CALLOUT
from core.page_look import Look
from ui.picture import Picture
from ui.simple_table import SimpleTable
from ui.text_box import TextBox
from ui.theme import (
    BODY_FONT,
    CODE_FONT,
    FONT_SIZE,
    HANDLES_WIDTH,
    HEADING_FONT,
    HEADING_SIZES,
    HEADING_WEIGHT,
    LINE_ICONS,
    PAGE_FONTS,
    SCALE,
    SMALL,
    THEME,
    face,
    icon,
    icon_font,
    px,
)
from ui.widgets import draw_emoji

PAGE = "▯"  # the marker of a link to a page without an icon
SHAPES = "•☐☑▾▸" + PAGE
# Also the width of the list marker: a nested block lines up with the text of the block above
INDENT_WIDTH = px(28)
# Between the left edge of the background and the marker; the border and the quote bar are here
EDGE = px(4)
MARKER_WIDTHS = {
    "text": 0,
    "h1": 0,
    "h2": 0,
    "h3": 0,
    "divider": 0,
    "image": 0,
    "table": 0,
    "code": px(20),
    "quote": px(16),
    "callout": px(44),
}
# Above and below the text; 4 for the others
PADDINGS = {
    "text": px(6),
    "h1": px(5),
    "h2": px(4),
    "h3": px(4),
    "code": px(20),
    "callout": px(14),
}
# Blocks that have their own window instead of text
CONTENTS = {"image": Picture, "table": SimpleTable}
# Space above the block
SPACES = {"h1": px(24), "h2": px(22), "h3": px(16), "code": px(4), "callout": px(4)}
HINTS = {
    "h1": "Heading 1",
    "h2": "Heading 2",
    "h3": "Heading 3",
    "todo": "To do",
    "bullet": "List",
    "number": "List",
    "toggle": "Toggle list",
    "quote": "Empty quote",
    "callout": "Type something…",
}
TEXT_HINT = "Write something, or type “/” for commands"  # only while the cursor is on that line


class Marker(wx.Panel):
    """The marker to the left of a block. Its label says which one it is.

    The shapes are drawn, so that they look the same on every computer.
    """

    def __init__(self, parent):
        super().__init__(parent)
        self.accent = THEME["accent"]
        self.SetBackgroundStyle(wx.BG_STYLE_PAINT)
        self.Bind(wx.EVT_PAINT, self.on_paint)

    def on_paint(self, event):
        width, height = self.GetClientSize()
        if not width:  # an empty buffer makes GTK stop drawing the rest of the window
            wx.PaintDC(self)
            return
        dc = wx.BufferedPaintDC(self)
        dc.SetBackground(wx.Brush(self.GetBackgroundColour()))
        dc.Clear()
        label, color = self.GetLabel(), self.GetForegroundColour()
        # emoji: the icon of the callout or of the linked page
        if label and label not in SHAPES and not label[0].isdigit():
            dc.SetTextForeground(color)
            draw_emoji(dc, label, wx.Rect(0, 0, width - px(4), height), FONT_SIZE)
            return
        gc = wx.GraphicsContext.Create(dc)
        # (0, 0) is now the center of the marker; leaves some space before the text
        gc.Translate(width / 2 - 2, height / 2)
        gc.SetBrush(wx.Brush(color))
        if label and label not in "•☐☑▾▸":  # a number or a page icon
            text = icon("page") if label == PAGE else label
            gc.SetFont(icon_font(FONT_SIZE) if label == PAGE else self.GetFont(), color)
            text_width, text_height = gc.GetTextExtent(text)
            gc.DrawText(text, -text_width / 2, -text_height / 2)
            return
        # The shapes grow with the display scale; the text is already large
        gc.Scale(SCALE, SCALE)
        if label == "•":
            gc.DrawEllipse(-3, -3, 6, 6)
        elif label == "☐":
            gc.SetBrush(wx.TRANSPARENT_BRUSH)
            gc.SetPen(wx.Pen(color, 1))
            gc.DrawRoundedRectangle(-8, -8, 16, 16, 3)
        elif label == "☑":
            gc.SetBrush(wx.Brush(self.accent))
            gc.DrawRoundedRectangle(-8, -8, 16, 16, 3)
            gc.SetPen(wx.Pen("white", 2))
            gc.StrokeLines([(-4, 0), (-1, 3), (4, -4)])
        elif label == "▾":
            gc.DrawLines([(-5, -3), (5, -3), (0, 4), (-5, -3)])
        elif label == "▸":
            gc.DrawLines([(-3, -5), (4, 0), (-3, 5), (-3, -5)])


class BlockRow(wx.Panel):
    def __init__(self, parent):
        super().__init__(parent, style=wx.FULL_REPAINT_ON_RESIZE)
        self.SetBackgroundStyle(wx.BG_STYLE_PAINT)
        self.shown = None  # a copy of the block on the screen
        self.content = None  # image or table
        self.look = None  # the values that decide how it looks
        self.faint = None  # color of the handles
        # The block's background, border and the quote bar on the left
        self.card = self.edge = self.bar = None
        self.space = 0
        self.handles = []  # the "+" and the handle, if they have been created
        self.marker = Marker(self)
        self.box = TextBox(self)
        sizer = wx.BoxSizer(wx.HORIZONTAL)
        self.margin = sizer.Add((0, 0))  # place of the handles; wider in nested blocks
        self.marker_item = sizer.Add(self.marker, 0, wx.TOP)
        self.box_item = sizer.Add(self.box, 1, wx.TOP | wx.BOTTOM | wx.RIGHT)
        self.inner = sizer
        outer = wx.BoxSizer(wx.VERTICAL)
        self.space_item = outer.Add((0, 0))
        outer.Add(sizer, 0, wx.EXPAND)
        self.SetSizer(outer)
        self.Bind(wx.EVT_PAINT, self.on_paint)
        for part in (self, self.marker, self.box):
            self.bind_hover(part)

    def bind_hover(self, part):
        part.Bind(wx.EVT_ENTER_WINDOW, self.on_hover)
        part.Bind(wx.EVT_LEAVE_WINDOW, self.on_hover)

    # The next three parts are created when first used: most rows never show them and long pages
    # open faster.

    @cached_property
    def plus(self):
        return self.make_handle(icon("add"), icon_font(9), 0, self.GetParent().on_plus)

    @cached_property
    def handle(self):
        return self.make_handle(
            "⠿" if face(LINE_ICONS) else "⋮⋮",
            wx.Font(wx.FontInfo(11)),
            HANDLES_WIDTH // 2,
            self.GetParent().on_drag_start,
        )

    @cached_property
    def line(self):
        """The line of a divider."""
        line = wx.Panel(self, size=(-1, 1))
        if not self.GetParent().readonly:
            line.Bind(wx.EVT_LEFT_DOWN, self.GetParent().on_box_click)
        self.bind_hover(line)
        self.inner.Add(line, 1, wx.TOP | wx.BOTTOM, px(10))
        return line

    def make_handle(self, label, font, x, action):
        handle = wx.StaticText(
            self,
            label=label,
            pos=(x, 0),
            size=(HANDLES_WIDTH // 2, -1),
            style=wx.ST_NO_AUTORESIZE | wx.ALIGN_CENTRE_HORIZONTAL,
        )
        handle.SetFont(font)
        handle.SetCursor(wx.Cursor(wx.CURSOR_HAND))
        handle.Bind(wx.EVT_LEFT_DOWN, action)
        handle.Hide()  # visible only while the mouse is over the row
        self.bind_hover(handle)
        self.handles.append(handle)
        self.place_handles()
        return handle

    def place_handles(self):
        """Centers the handles on the first line of the text."""
        for handle in self.handles:
            top = (
                self.space
                + self.box_item.GetBorder()
                + (self.box.GetCharHeight() + 2 - handle.GetCharHeight()) // 2
            )
            handle.SetPosition((handle.GetPosition().x, top))
            handle.SetForegroundColour(self.faint)

    def on_hover(self, event):
        """Runs when the mouse leaves the row.

        Also called when the mouse moves between parts of the row, so its real position is checked.
        """
        event.Skip()
        inside = (
            self.GetScreenRect().Contains(wx.GetMousePosition()) and not self.GetParent().readonly
        )
        for handle in (self.plus, self.handle) if inside else self.handles:
            handle.Show(inside)

    def on_paint(self, event):
        """Draws the rounded background behind the text and the quote bar."""
        dc = wx.AutoBufferedPaintDC(self)
        dc.SetBackground(wx.Brush(self.GetBackgroundColour()))
        dc.Clear()
        gc = wx.GraphicsContext.Create(dc)
        width, height = self.GetClientSize()
        left, top = self.marker.GetPosition().x - EDGE, self.space
        gc.SetBrush(wx.Brush(self.card))
        gc.SetPen(wx.Pen(self.edge) if self.edge else wx.TRANSPARENT_PEN)
        gc.DrawRoundedRectangle(
            left,
            top,
            width - left - 1,
            height - top - 1,
            px(10) if self.shown.type in ("code", "callout") else px(4),
        )
        if self.bar:
            gc.SetPen(wx.TRANSPARENT_PEN)
            gc.SetBrush(wx.Brush(self.bar))
            gc.DrawRectangle(left, top + px(4), 3, height - top - px(8))

    def show(self, block, theme, selected, page=None):
        """Writes the block to the row.

        Touches only the parts that changed. page: the page's font and size.
        """
        page = page or Look()
        same_text = self.shown is not None and (block.text, block.styles) == (
            self.shown.text,
            self.shown.styles,
        )
        if self.box.GetValue() != block.text:
            self.box.ChangeValue(block.text)  # unlike SetValue, does not send EVT_TEXT
        look = (
            block.type,
            block.checked,
            block.color,
            block.indent,
            theme["back"],
            page.font,
            page.small,
            selected,
        )
        if look != self.look:
            self.set_look(block, theme, selected, page)
        if not same_text or look != self.look:
            self.paint(block, theme)
        if self.content:
            self.content.show(
                replace(block),
                theme,
                self.card,
                self.make_font(replace(block, type="text"), False, page),
            )
        self.look = look
        self.shown = replace(block)

    def set_content(self, block_type):
        """Image and table blocks have their own window in place of the text box."""
        kind = CONTENTS.get(block_type)
        if self.content and not isinstance(self.content, kind or ()):
            self.inner.Detach(self.content)
            self.content.Hide()
            wx.CallAfter(self.content.Destroy)  # it may be inside its own event right now
            self.content = None
        if kind and not self.content:
            self.content = kind(self)
            self.inner.Add(self.content, 1, wx.TOP | wx.BOTTOM, px(6))
            for event in (wx.EVT_ENTER_WINDOW, wx.EVT_LEAVE_WINDOW):
                self.content.Bind(event, self.on_hover)

    def content_width(self):
        """The width an image or table can use."""
        return max(self.GetClientSize().width - self.content.GetPosition().x, px(40))

    def fit_height(self):
        """Fits the height to the content; returns True if it changed."""
        return (self.content or self.box).fit_height()

    def paint(self, block, theme):
        self.box.paint(block.styles, theme)
        self.box.show_hint(self.box.HasFocus())

    def set_look(self, block, theme, selected, page):
        done = block.type == "todo" and block.checked
        divider = block.type == "divider"
        readonly = self.GetParent().readonly
        self.box.SetEditable(block.type != "page" and not readonly)
        self.set_content(block.type)
        # A new row already has the cursors of plain text
        if block.type != (self.shown.type if self.shown else "text"):
            self.box.SetCursor(
                wx.Cursor(wx.CURSOR_HAND if block.type == "page" else wx.CURSOR_IBEAM)
            )
            clickable = block.type in ("todo", "toggle", "callout") and not readonly
            self.marker.SetCursor(wx.Cursor(wx.CURSOR_HAND if clickable else wx.CURSOR_ARROW))
        self.box.Show(not divider and not self.content)
        if divider or "line" in vars(self):  # if it has been created
            self.line.Show(divider)
            self.line.SetBackgroundColour(theme["line"])
        self.box.SetFont(self.make_font(block, done, page))
        # The number in a numbered list
        self.marker.SetFont(self.make_font(replace(block, type="text"), False, page))
        self.set_spacing(block)

        text = theme["faint"] if done else theme["text"]
        back = theme["code"] if block.type == "code" else theme["back"]
        if block.color.endswith("_back"):
            back = theme[block.color]
        elif block.color and not done:
            text = theme[block.color]
        self.card = theme["select"] if selected else back
        self.edge = (
            theme["line"]
            if block.type == "callout" and not block.color.endswith("_back")
            else None
        )
        self.bar = text if block.type == "quote" else None
        self.SetBackgroundColour(theme["back"])
        self.faint = theme["faint"]
        self.place_handles()
        self.marker.accent = theme["accent"]
        self.marker.SetForegroundColour(theme["soft"] if block.type in ("page", "todo") else text)
        self.marker.SetBackgroundColour(self.card)
        self.box.SetBackgroundColour(self.card)
        # SetFont turns the letters black, and wx ignores setting the same color again
        self.box.SetForegroundColour(wx.NullColour)
        self.box.SetForegroundColour(text)
        hint = TEXT_HINT if block.type == "text" else HINTS.get(block.type, "")
        self.box.set_hint("" if readonly else hint, block.type != "text", theme["faint"])
        self.Refresh()

    def make_font(self, block, done, page):
        names = PAGE_FONTS.get(
            page.font, HEADING_FONT if block.type in HEADING_SIZES else BODY_FONT
        )
        if block.type == "code":
            names = CODE_FONT
        size = (10.5 if block.type == "code" else HEADING_SIZES.get(block.type, FONT_SIZE)) * (
            SMALL if page.small else 1
        )
        weight = (
            HEADING_WEIGHT if block.type in HEADING_SIZES else 500 if block.type == "page" else 400
        )
        return wx.Font(wx.FontInfo(size).FaceName(face(names)).Weight(weight).Strikethrough(done))

    def set_spacing(self, block):
        """The spacing of each type; the marker is centered on the first line of the text."""
        padding = PADDINGS.get(block.type, px(4))
        self.space = SPACES.get(block.type, 0)
        self.space_item.AssignSpacer(0, self.space)
        self.margin.AssignSpacer(HANDLES_WIDTH + block.indent * INDENT_WIDTH + EDGE, 0)
        line_height = self.box.GetCharHeight() + 2
        self.marker.SetMinSize((MARKER_WIDTHS.get(block.type, INDENT_WIDTH), line_height))
        self.marker_item.SetBorder(padding)
        self.box_item.SetBorder(padding)

    def set_marker(self, block, number, page_icon=""):
        """page_icon: for a link block, the icon of the page it opens."""
        label = {
            "bullet": "•",
            "number": f"{number}.",
            "todo": "☑" if block.checked else "☐",
            "toggle": "▾" if block.open else "▸",
            "callout": block.icon or CALLOUT,
            "page": page_icon or PAGE,
        }.get(block.type, "")
        if label != self.marker.GetLabel():
            self.marker.SetLabel(label)
            self.marker.Refresh()
