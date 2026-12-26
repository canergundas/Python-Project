"""Above the page title: the cover, the large icon and the buttons shown on hover."""

import random
from dataclasses import replace

import wx

from core.emojis import find_emojis
from core.page_look import Look
from ui.emoji_picker import pick_emoji
from ui.menu import show_menu
from ui.pictures import fill_area, pick_image, read_image
from ui.theme import COLOR_NAMES, PAGE_TOP, THEME, px
from ui.widgets import FlatButton, draw_icon

COVER = px(200)  # height of the cover
ICON = px(78)  # box of the large icon
BUTTONS = px(32)  # row of the buttons
MIXES = [
    ("Sunset", "orange-pink"),
    ("Night", "blue-purple"),
    ("Forest", "green-blue"),
    ("Dawn", "yellow-red"),
]


class PageHead(wx.Panel):
    def __init__(self, parent, frame, title, left=0, top=PAGE_TOP):
        """frame: the main window, with look, set_look(look) and images.

        title: the title box below; the buttons also show while the mouse is over it. left: where
        the text starts. top: the space above without cover and icon.
        """
        super().__init__(parent)
        self.frame, self.title, self.left, self.top = frame, title, left, top
        self.theme = THEME
        self.look = Look()
        # The original cover image, and the one cut to fit the screen
        self.image = self.bitmap = None
        self.SetBackgroundStyle(wx.BG_STYLE_PAINT)
        self.add_icon = self.button("Add icon", "smile", self.random_icon)
        self.add_cover = self.button(
            "Add cover", "picture", lambda: self.change(cover=random.choice(MIXES)[1])
        )
        self.change_cover = self.button("Change cover", "", self.cover_menu)
        self.Bind(wx.EVT_PAINT, self.on_paint)
        self.Bind(wx.EVT_SIZE, self.on_size)
        self.Bind(wx.EVT_LEFT_DOWN, self.on_click)
        self.Bind(wx.EVT_MOTION, self.on_motion)
        for window in (self, title, self.add_icon, self.add_cover, self.change_cover):
            window.Bind(wx.EVT_ENTER_WINDOW, self.on_hover)
            window.Bind(wx.EVT_LEAVE_WINDOW, self.on_hover)
        self.show(self.look)

    def button(self, label, icon, action):
        button = FlatButton(self, label, icon)
        button.Bind(wx.EVT_BUTTON, lambda event: action())
        button.Hide()  # visible only while the mouse is here
        return button

    def set_theme(self, theme):
        self.theme = theme
        self.add_icon.set_theme(theme)
        self.add_cover.set_theme(theme)
        self.change_cover.set_theme(theme, "popup")
        self.Refresh()

    # --- Layout ---

    def icon_box(self):
        return wx.Rect(
            self.left - px(4),
            COVER - ICON // 2 if self.look.cover else self.top - px(20),
            ICON,
            ICON,
        )

    def show(self, look):
        if look.cover != self.look.cover or not look.cover:
            self.bitmap = None
            kind, _, name = look.cover.partition(":")
            self.image = read_image(self.frame.images.load(name)) if kind == "image" else None
        self.look = look
        height = (
            self.icon_box().GetBottom()
            if look.icon
            else COVER
            if look.cover
            else self.top - BUTTONS
        )
        self.SetMinSize((-1, height + BUTTONS))
        self.set_left(self.left)
        self.on_hover()

    def set_left(self, left):
        """The page is centered, so where the text starts depends on the width of the window."""
        self.left = left
        y = self.GetMinSize().height - BUTTONS + 2
        x = left - px(6)
        if not self.look.icon:
            self.add_icon.SetPosition((x, y))
            x += self.add_icon.GetSize().width
        self.add_cover.SetPosition((x, y))
        self.change_cover.SetPosition(
            (
                self.GetClientSize().width - self.change_cover.GetSize().width - px(24),
                COVER - px(40),
            )
        )
        self.Refresh()

    def on_size(self, event):
        event.Skip()
        self.bitmap = None
        self.set_left(self.left)

    # --- Mouse ---

    def on_hover(self, event=None):
        """Also called when the mouse moves between the parts, so its real position is checked."""
        if event:
            event.Skip()
        mouse = wx.GetMousePosition()
        inside = any(
            window.IsShown() and window.GetScreenRect().Contains(mouse)
            for window in (self, self.title)
        )
        self.add_icon.Show(inside and not self.look.icon)
        self.add_cover.Show(inside and not self.look.cover)
        self.change_cover.Show(inside and bool(self.look.cover))

    def on_motion(self, event):
        on_icon = self.look.icon and self.icon_box().Contains(event.GetPosition())
        self.SetCursor(wx.Cursor(wx.CURSOR_HAND if on_icon else wx.CURSOR_ARROW))

    def on_click(self, event):
        if self.look.icon and self.icon_box().Contains(event.GetPosition()):
            place = self.ClientToScreen(self.icon_box().GetBottomLeft())
            pick_emoji(self, lambda emoji: self.change(icon=emoji), place, removable=True)
        else:
            event.Skip()

    # --- Changing ---

    def change(self, **values):
        self.frame.set_look(replace(self.look, **values))

    def random_icon(self):
        """Like Notion: first adds a random icon; clicking it changes it."""
        self.change(
            icon=random.choice([emoji for _, emojis in find_emojis("") for emoji in emojis])
        )

    def cover_menu(self):
        colors = [
            (name, lambda value=value: self.change(cover=value), ("block", value + "_back"))
            for name, value in COLOR_NAMES
        ]
        show_menu(
            self,
            [
                ("Choose image…", self.pick_cover, "picture"),
                ("Color", colors, "color"),
                (
                    "Gradient",
                    [
                        (name, lambda value=value: self.change(cover=value))
                        for name, value in MIXES
                    ],
                    "color",
                ),
                None,
                ("Remove cover", lambda: self.change(cover=""), "trash"),
            ],
            self.change_cover.ClientToScreen((0, px(32))),
        )

    def pick_cover(self):
        name = pick_image(self, self.frame.images)
        if name:
            self.change(cover="image:" + name)

    # --- Drawing ---

    def on_paint(self, event):
        dc = wx.AutoBufferedPaintDC(self)
        dc.SetBackground(wx.Brush(self.theme["back"]))
        dc.Clear()
        area = wx.Rect(0, 0, self.GetClientSize().width, COVER)
        if self.image and area.width:
            self.bitmap = self.bitmap or wx.Bitmap(fill_area(self.image, area.width, COVER))
            dc.DrawBitmap(self.bitmap, 0, 0)
        elif self.look.cover and not self.look.cover.startswith("image:"):
            first, _, second = self.look.cover.partition("-")
            if second:
                dc.GradientFillLinear(
                    area, wx.Colour(self.theme[first]), wx.Colour(self.theme[second]), wx.EAST
                )
            else:
                dc.SetPen(wx.TRANSPARENT_PEN)
                dc.SetBrush(wx.Brush(self.theme[first + "_back"]))
                dc.DrawRectangle(area)
        if self.look.icon:
            draw_icon(dc, self.look.icon, self.icon_box(), self.theme["text"], 44)
