"""How the program looks: Notion's colors, fonts and sizes. All windows take them from here."""

import ctypes
import sys
from functools import cache

import wx

# Display scale: 1.25 for 125% on Windows. The Mac scales by itself.
SCALE = ctypes.windll.user32.GetDpiForSystem() / 96 if sys.platform == "win32" else 1


def px(size):
    """Converts a pixel size at 100% to the display scale.

    Text sizes are in points and grow by themselves.
    """
    return round(size * SCALE)


# (on Windows, on Mac or if the first is missing); face() picks the one found on the computer
BODY_FONT = ("Segoe UI", "Helvetica Neue")
# A text box can show weight 600 only with a separate font
HEADING_FONT = ("Segoe UI Semibold", "Helvetica Neue")
CODE_FONT = ("Consolas", "Menlo", "DejaVu Sans Mono")
SERIF_FONT = ("Georgia",)
ICON_FONT = ("Segoe UI Symbol", "Apple Symbols")
EMOJI_FONT = ("Segoe UI Emoji", "Apple Color Emoji")
LINE_ICONS = ("Segoe MDL2 Assets",)  # the thin line icons of Windows 10 and 11
# Notion gives sizes in pixels: 16 pixels are 12 points
FONT_SIZE = 12
TITLE_SIZE = 30  # page title
HEADING_SIZES = {"h1": 22.5, "h2": 18, "h3": 15}
HEADING_WEIGHT = 600
UI_SIZE = 10.5  # sidebar, menus, top bar

PAGE_FONTS = {"serif": SERIF_FONT, "mono": CODE_FONT}  # the font chosen in the page's "⋯" menu
SMALL = 0.875  # scale of all text while "Small text" is on
# In a wide window the page is centered and the lines do not grow further
PAGE_WIDTH = px(708)
PAGE_TOP = px(60)
HANDLES_WIDTH = px(48)  # the "+" and the handle to the left of the page
SIDEBAR_WIDTH = px(240)
ROW_HEIGHT = px(30)  # rows of the sidebar and menus
PATH_HEIGHT = px(44)  # top bar
QUICK_WIDTH = px(600)  # the Ctrl+K window
GAP = px(8)  # space between components

# The dark colors were read from the color variables of Notion's own page.
DARK = {
    "back": "#191919",
    "text": "#F0EFED",
    "soft": "#ADA9A3",
    "faint": "#7D7A75",
    "accent": "#2383E2",
    "select": "#213041",
    "code": "#202020",
    "inline": "#EB5757",
    "inline_back": "#292928",
    "quote": "#F0EFED",
    "line": "#383836",
    "hover": "#2C2C2B",
    "side": "#202020",
    "side_text": "#ADA9A3",
    "side_select": "#2C2C2B",
    "side_text_select": "#F0EFED",
    "popup": "#252525",
    "search": "#2C2C2B",
    "search_text": "#F0EFED",
    "button": "#2C2C2B",
    "button_text": "#F0EFED",
    "column": "#191919",
    "card": "#202020",
    "card_text": "#F0EFED",
    "drop": "#213041",
    "gray": "#7D7A75",
    "brown": "#9F765A",
    "orange": "#D27B2D",
    "yellow": "#CB9434",
    "green": "#50946E",
    "blue": "#387DC9",
    "purple": "#9A6BB4",
    "pink": "#C14C8A",
    "red": "#CF5148",
    "gray_back": "#383836",
    "brown_back": "#45362D",
    "orange_back": "#53361F",
    "yellow_back": "#504425",
    "green_back": "#263D30",
    "blue_back": "#233850",
    "purple_back": "#3C2D47",
    "pink_back": "#4E2B3C",
    "red_back": "#502C29",
}
LIGHT = {
    "back": "#FFFFFF",
    "text": "#37352F",
    "soft": "#5F5E5B",
    "faint": "#91918E",
    "accent": "#2383E2",
    "select": "#D3E7F9",
    "code": "#F7F6F3",
    "inline": "#EB5757",
    "inline_back": "#EDECEA",
    "quote": "#37352F",
    "line": "#E3E2E0",
    "hover": "#EFEFED",
    "side": "#F7F7F5",
    "side_text": "#5F5E5B",
    "side_select": "#EFEFED",
    "side_text_select": "#37352F",
    "popup": "#FFFFFF",
    "search": "#EFEFED",
    "search_text": "#37352F",
    "button": "#EFEFED",
    "button_text": "#37352F",
    "column": "#FFFFFF",
    "card": "#FFFFFF",
    "card_text": "#37352F",
    "drop": "#D3E7F9",
    "gray": "#787774",
    "brown": "#9F6B53",
    "orange": "#D9730D",
    "yellow": "#CB912F",
    "green": "#448361",
    "blue": "#337EA9",
    "purple": "#9065B0",
    "pink": "#C14C8A",
    "red": "#D44C47",
    "gray_back": "#F1F1EF",
    "brown_back": "#F4EEEE",
    "orange_back": "#FBECDD",
    "yellow_back": "#FBF3DB",
    "green_back": "#EDF3EC",
    "blue_back": "#E7F3F8",
    "purple_back": "#F6F3F9",
    "pink_back": "#FAF1F5",
    "red_back": "#FDEBEC",
}
THEME = dict(DARK)  # the program's current colors; all windows read this
# (icon in the LINE_ICONS font, character drawn with ICON_FONT if that font is missing)
ICONS = {
    "page": ("\ue8a5", "📄"),
    "database": ("\ue80a", "▦"),
    "search": ("\ue721", "⌕"),
    "home": ("\ue80f", "⌂"),
    "add": ("\ue710", "+"),
    "more": ("\ue712", "⋯"),
    "trash": ("\ue74d", "🗑"),
    "star": ("\ue734", "☆"),
    "star_on": ("\ue735", "★"),
    "history": ("\ue81c", "◷"),
    "right": ("\ue76c", "›"),
    "down": ("\ue70d", "⌄"),
    "left": ("\ue76b", "‹"),
    "hide": ("\ue8a0", "«"),
    "back": ("\ue72b", "←"),
    "forward": ("\ue72a", "→"),
    "settings": ("\ue713", "⚙"),
    "link": ("\ue71b", "↗"),
    "sun": ("\ue706", "☀"),
    "close": ("\ue711", "×"),
    "smile": ("\ue76e", "☺"),
    "picture": ("\ueb9f", "▨"),
    "font": ("\ue8d2", "A"),
    "small": ("\ue8e7", "a"),
    "wide": ("\ue740", "↔"),
    "theme": ("\ue708", "☾"),
    "edit": ("\ue70f", "✎"),
    "turn": ("\ue8ab", "⇄"),
    "color": ("\ue790", "A"),
    "copy": ("\ue8c8", "⧉"),
    "import": ("\ue896", "↓"),
    "export": ("\ue898", "↑"),
}
COLOR_NAMES = [
    ("Gray", "gray"),
    ("Brown", "brown"),
    ("Orange", "orange"),
    ("Yellow", "yellow"),
    ("Green", "green"),
    ("Blue", "blue"),
    ("Purple", "purple"),
    ("Pink", "pink"),
    ("Red", "red"),
]


@cache
def face(names):
    """The first of the names found on this computer.

    An empty text, meaning the system font, if there is none.
    """
    return next((name for name in names if wx.FontEnumerator.IsValidFacename(name)), "")


def icon(name):
    return ICONS[name][0 if face(LINE_ICONS) else 1]


def icon_font(size=UI_SIZE):
    return wx.Font(wx.FontInfo(size).FaceName(face(LINE_ICONS) or face(ICON_FONT)))


def use_theme(name):
    """Changes THEME; open windows take the new colors when they are rebuilt."""
    THEME.update(LIGHT if name == "light" else DARK)


def color_title_bar(window):
    if sys.platform == "win32":
        dark = ctypes.c_int(THEME["back"] == DARK["back"])  # 20: DWMWA_USE_IMMERSIVE_DARK_MODE
        ctypes.windll.dwmapi.DwmSetWindowAttribute(
            ctypes.c_void_p(window.GetHandle()), 20, ctypes.byref(dark), 4
        )


def round_corners(window):
    """Windows 11 rounds the corners of a borderless window and gives it a shadow.

    Windows 10 ignores this.
    """
    if sys.platform == "win32":
        corner = ctypes.c_int(2)  # DWMWCP_ROUND
        ctypes.windll.dwmapi.DwmSetWindowAttribute(
            ctypes.c_void_p(window.GetHandle()), 33, ctypes.byref(corner), 4
        )


def color_scrollbar(window, theme):
    """Windows draws the scrollbar and wx.Choice.

    Their colors change only with Windows' own theme.
    """
    if sys.platform == "win32":
        dark = "DarkMode_CFD" if isinstance(window, wx.Choice) else "DarkMode_Explorer"
        name = dark if theme["back"] == DARK["back"] else "Explorer"
        ctypes.windll.uxtheme.SetWindowTheme(ctypes.c_void_p(window.GetHandle()), name, None)
