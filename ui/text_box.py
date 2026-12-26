"""A text box that grows with its text: used for blocks, the page title and table cells."""

from functools import cached_property

import wx
from wx.lib.stattext import GenStaticText

from core.styles import ALL, BOLD, CODE, COLORS, ITALIC, STRIKE, UNDERLINE, runs
from ui.theme import CODE_FONT, face

GTK = wx.Platform == "__WXGTK__"
HINT_PLACE = wx.Point(3, 0)  # where the hint starts inside the box


class TextBox(wx.TextCtrl):
    """A text box whose height follows its text."""

    def __init__(self, parent):
        super().__init__(
            parent,
            style=wx.TE_MULTILINE
            | wx.TE_NO_VSCROLL
            | wx.TE_RICH2
            | wx.TE_PROCESS_TAB
            | wx.TE_AUTO_URL
            | wx.BORDER_NONE,
        )
        self.hint_text = ""
        self.hint_always = False  # False: visible only while the cursor is in the box
        self.hint_color = None
        if GTK:
            self.Bind(wx.EVT_SIZE, self.on_grow)

    def on_grow(self, event):
        """Scrolls back to the first line once the box has grown.

        GTK scrolls to a new line before the box grows, which hides the first line.
        """
        event.Skip()
        wx.CallLater(50, lambda: self and self.ShowPosition(0))

    def SetFont(self, font):
        """GTK empties and refills the box to change its font.

        That must not look like typing, or redo is lost.
        """
        with wx.EventBlocker(self, wx.wxEVT_TEXT):
            return super().SetFont(font)

    @cached_property
    def hint(self):
        """The faint text.

        Created when first used: most boxes are full, and 200 boxes should not mean 200 more
        windows.
        """
        if GTK:  # a GTK text box cannot hold a child: the hint lies on top of it instead
            hint = GenStaticText(self.GetParent())
            for kind in (wx.EVT_MOVE, wx.EVT_SIZE):
                self.Bind(kind, self.on_move)
        else:
            hint = wx.StaticText(self, pos=HINT_PLACE)
        hint.SetCursor(wx.Cursor(wx.CURSOR_IBEAM))
        hint.Bind(wx.EVT_LEFT_DOWN, lambda event: self.SetFocus())
        hint.Hide()
        return hint

    def set_hint(self, text, always, color):
        self.hint_text, self.hint_always, self.hint_color = text, always, color
        self.show_hint(self.HasFocus())

    def show_hint(self, focused):
        """The faint text that says what to write in an empty box."""
        visible = not GTK or self.IsShown()  # elsewhere a child hides together with the box
        if visible and self.hint_text and self.IsEmpty() and (focused or self.hint_always):
            self.hint.SetFont(self.GetFont())
            self.hint.SetForegroundColour(self.hint_color)
            self.hint.SetBackgroundColour(self.GetBackgroundColour())
            self.hint.SetLabel(self.hint_text)
            self.hint.Show()
            self.place_hint()
        elif "hint" in vars(self):  # if it has been created
            self.hint.Hide()

    def on_move(self, event):
        event.Skip()
        self.place_hint()

    def place_hint(self):
        """Keeps a hint that is not a child of the box on top of it."""
        if self.hint.GetParent() != self:
            self.hint.SetPosition(self.GetPosition() + HINT_PLACE)
            self.hint.Raise()

    def fit_height(self):
        """Sets the height needed; returns True if it changed."""
        first = self.PositionToCoords(0).y
        last = self.PositionToCoords(self.GetLastPosition()).y
        height = last - first + self.GetCharHeight() + 4
        changed = height != self.GetMinSize().height
        self.SetMinSize((-1, height))
        return changed

    # Windows counts an emoji as two characters, Python as one. The next two functions convert
    # between them.
    def get_selected_range(self):
        start, end = self.GetSelection()
        return len(self.GetRange(0, start)), len(self.GetRange(0, end))

    def to_position(self, cursor):
        if GTK:  # counts emojis like Python
            return cursor
        return len(self.GetValue()[:cursor].encode("utf-16-le")) // 2

    def set_cursor(self, cursor):
        self.SetInsertionPoint(self.to_position(cursor))

    def paint(self, styles, theme):
        """Sets all letters back to the block's own font, then applies the styles."""
        font, color, back = self.GetFont(), self.GetForegroundColour(), self.GetBackgroundColour()
        self.SetStyle(0, self.GetLastPosition(), wx.TextAttr(color, back, font))
        for start, end, value in runs(styles):
            part = wx.Font(font)
            if value & BOLD:
                part.MakeBold()
            if value & ITALIC:
                part.MakeItalic()
            if value & UNDERLINE:
                part.MakeUnderlined()
            if value & STRIKE:
                part.MakeStrikethrough()
            if value & CODE:
                part.SetFaceName(face(CODE_FONT))
            letter, behind = (
                (theme["inline"], theme["inline_back"]) if value & CODE else (color, back)
            )
            chosen = COLORS[value // ALL]
            if chosen.endswith("_back"):
                behind = theme[chosen]
            elif chosen:
                letter = theme[chosen]
            if value:
                self.SetStyle(
                    self.to_position(start),
                    self.to_position(end),
                    wx.TextAttr(letter, behind, part),
                )


def is_altgr(event):
    """AltGr types @ # { € on a Turkish keyboard.

    Windows reports it as Ctrl+Alt, wx sometimes only as Ctrl.
    """
    return event.ControlDown() and (event.AltDown() or wx.GetKeyState(wx.WXK_ALT))
