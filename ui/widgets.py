"""Shared drawing (rounded box, tag, checkbox) and Notion's borderless button."""

from functools import cache
from math import ceil

import wx

from ui.theme import BODY_FONT, EMOJI_FONT, ICONS, SCALE, THEME, UI_SIZE, face, icon, icon_font, px

ICONS.update(
    {
        "table": ("\ue80a", "▦"),
        "board": ("\ueca5", "▥"),
        "list": ("\ue8fd", "☰"),
        "filter": ("\ue71c", "▽"),
        "sort": ("\ue8cb", "⇅"),
        "check": ("\ue73e", "✓"),
        "title": ("Aa", "Aa"),
        "text": ("\ue8e3", "≡"),
        "number": ("#", "#"),
        "select": ("\ue70d", "⌄"),
        "multi_select": ("\ue8fd", "☰"),
        "calendar": ("\ue787", "▦"),
        "gallery": ("\uf0e2", "▤"),
        "date": ("\ue787", "▦"),
        "checkbox": ("\ue73a", "☑"),
    }
)


@cache
def ui_font(size=UI_SIZE, weight=400):
    return wx.Font(wx.FontInfo(size).FaceName(face(BODY_FONT)).Weight(weight))


def draw_round(dc, rect, radius, fill, line=None):
    """A box with rounded corners; uses GraphicsContext because wx.DC draws rough corners."""
    context = wx.GraphicsContext.Create(dc)
    context.SetBrush(wx.Brush(fill))
    context.SetPen(wx.Pen(line) if line else wx.TRANSPARENT_PEN)
    context.DrawRoundedRectangle(rect.x, rect.y, rect.width - 1, rect.height - 1, radius)


def draw_text(dc, text, rect, align=wx.ALIGN_LEFT):
    """Centers the text vertically; shortens it with … if it does not fit."""
    text = wx.Control.Ellipsize(
        text, dc, wx.ELLIPSIZE_END, max(rect.width, 0), wx.ELLIPSIZE_FLAGS_NONE
    )
    dc.DrawLabel(text, rect, align | wx.ALIGN_CENTRE_VERTICAL)


@cache
def emoji_bitmap(emoji, size):
    """A color picture of the emoji with a transparent background; None without Direct2D (Mac).

    Direct2D is the only way to draw color emojis on Windows. It does not draw directly in the
    window, because it does not recognize AutoBufferedPaintDC.
    """
    direct = wx.GraphicsRenderer.GetDirect2DRenderer()
    if not direct:
        return None
    # The bitmap does not know the display scale, so we enlarge it
    font = wx.Font(wx.FontInfo(size * SCALE).FaceName(face(EMOJI_FONT)))
    ruler = direct.CreateMeasuringContext()
    ruler.SetFont(font, wx.BLACK)
    width, height = (ceil(length) for length in ruler.GetTextExtent(emoji))
    image = wx.Image(width, height)
    image.SetAlpha(bytes(width * height))  # all pixels transparent
    context = direct.CreateContextFromImage(image)
    context.SetFont(font, wx.BLACK)
    context.DrawText(emoji, 0, 0)
    del context  # the drawing only reaches the bitmap now
    return wx.Bitmap(image)


def draw_emoji(dc, emoji, rect, size):
    bitmap = emoji_bitmap(emoji, size)
    if bitmap:
        dc.DrawBitmap(
            bitmap,
            rect.x + (rect.width - bitmap.GetWidth()) // 2,
            rect.y + (rect.height - bitmap.GetHeight()) // 2,
        )
    else:
        dc.SetFont(wx.Font(wx.FontInfo(size).FaceName(face(EMOJI_FONT))))
        dc.DrawLabel(emoji, rect, wx.ALIGN_CENTRE)


def draw_icon(dc, name, rect, color, size=UI_SIZE):
    """name: a name in ICONS, or an emoji that is the icon of a page."""
    if name not in ICONS:
        dc.SetTextForeground(color)
        draw_emoji(dc, name, rect, size)
        return
    dc.SetFont(ui_font(size) if name in ("title", "number") else icon_font(size))
    dc.SetTextForeground(color)
    dc.DrawLabel(icon(name), rect, wx.ALIGN_CENTRE)


def tag_width(dc, text):
    return dc.GetTextExtent(text).width + px(12)


def draw_tag(dc, text, rect, fill, color):
    """Draws a colored tag at the left of rect and returns its width."""
    width = min(tag_width(dc, text), rect.width)
    draw_round(dc, wx.Rect(rect.x, rect.y + (rect.height - px(20)) // 2, width, px(20)), 3, fill)
    dc.SetTextForeground(color)
    draw_text(dc, text, wx.Rect(rect.x + px(6), rect.y, width - px(12), rect.height))
    return width


def draw_check(dc, x, y, checked, theme):
    box = wx.Rect(x, y, px(16), px(16))
    draw_round(
        dc,
        box,
        3,
        theme["accent"] if checked else theme["back"],
        theme["accent"] if checked else theme["soft"],
    )
    if checked:
        draw_icon(dc, "check", box, wx.WHITE, 8)


def draw_switch(dc, x, y, on, theme):
    """The switch in a menu."""
    draw_round(dc, wx.Rect(x, y, px(26), px(14)), px(7), theme["accent" if on else "faint"])
    draw_round(dc, wx.Rect(x + (px(14) if on else 2), y + 2, px(11), px(11)), px(5), wx.WHITE)


class FlatButton(wx.Control):
    """A borderless button.

    Its background lights up on hover. kind: "" plain, "primary" blue, "chip" rounded tag.
    """

    def __init__(self, parent, label="", icon="", kind="", button_id=wx.ID_ANY):
        super().__init__(parent, button_id, style=wx.BORDER_NONE | wx.WANTS_CHARS)
        self.icon, self.kind = icon, kind
        self.active = False  # the selected tab
        self.color = "faint"  # the color of the text and icon in the theme
        self.hovered = self.pressed = False
        self.theme, self.back = THEME, "back"
        self.SetBackgroundStyle(wx.BG_STYLE_PAINT)
        self.set_label(label)
        self.Bind(wx.EVT_PAINT, self.on_paint)
        self.Bind(wx.EVT_ENTER_WINDOW, lambda event: self.set_hovered(True))
        self.Bind(wx.EVT_LEAVE_WINDOW, lambda event: self.set_hovered(False))
        self.Bind(wx.EVT_LEFT_DOWN, self.on_press)
        self.Bind(wx.EVT_LEFT_UP, self.on_release)
        self.Bind(wx.EVT_KEY_DOWN, self.on_key)
        for kind in (wx.EVT_SET_FOCUS, wx.EVT_KILL_FOCUS):
            self.Bind(kind, lambda event: self.Refresh())

    def set_label(self, label):
        self.SetLabel(label)
        dc = wx.ClientDC(self)
        dc.SetFont(ui_font())
        width = (
            (dc.GetTextExtent(label).width if label else 0)
            + (px(22) if self.icon else 0)
            + (px(16) if label else px(6))
        )
        size = wx.Size(width, px(24) if self.kind == "chip" else px(28))
        self.SetMinSize(size)
        self.SetSize(size)

    def set_theme(self, theme, back="back"):
        self.theme, self.back = theme, back
        self.Refresh()

    def set_hovered(self, hovered):
        self.hovered, self.pressed = hovered, False
        self.Refresh()

    def on_press(self, event):
        self.pressed = True  # no Skip: the clicked button must not take the keyboard focus

    def on_release(self, event):
        if self.pressed:  # a click pressed elsewhere and released here does not count
            self.pressed = False
            self.click()

    def on_key(self, event):
        if event.GetKeyCode() in (wx.WXK_RETURN, wx.WXK_NUMPAD_ENTER, wx.WXK_SPACE):
            self.click()
        elif not self.HandleAsNavigationKey(event):  # Tab moves to the next button
            event.Skip()

    def click(self):
        event = wx.CommandEvent(wx.wxEVT_BUTTON, self.GetId())
        event.SetEventObject(self)
        self.GetEventHandler().ProcessEvent(event)

    def on_paint(self, event):
        theme, rect = self.theme, self.GetClientRect()
        dc = wx.AutoBufferedPaintDC(self)
        dc.SetBackground(wx.Brush(theme[self.back]))
        dc.Clear()
        color = theme["text" if self.active else self.color if self.IsEnabled() else "line"]
        fill = theme["hover"] if self.active or self.hovered else theme[self.back]
        if self.kind == "chip":
            color, fill = theme["accent"], theme["select"]
        elif self.kind == "primary" and self.IsEnabled():
            color, fill = wx.WHITE, theme["accent"]
        draw_round(
            dc,
            rect,
            px(12) if self.kind == "chip" else px(6),
            fill,
            theme["accent"] if self.HasFocus() else None,
        )
        x = px(8) if self.GetLabel() else 0
        if self.icon:
            draw_icon(
                dc, self.icon, wx.Rect(x, 0, px(16) if x else rect.width, rect.height), color
            )
            x += px(22)
        dc.SetFont(ui_font())
        dc.SetTextForeground(color)
        draw_text(dc, self.GetLabel(), wx.Rect(x, 0, rect.width - x, rect.height))
