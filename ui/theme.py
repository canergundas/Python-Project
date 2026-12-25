"""Programın görünüşü: "Çini" renkleri, yazı tipleri ve ölçüler. Bütün pencereler buradan alır."""
import ctypes
import sys
from functools import cache

import wx

# (Windows'ta, Mac'te ya da ilki yoksa); face() bilgisayarda bulunanı seçer
BODY_FONT = ("Segoe UI", "Helvetica Neue")
HEADING_FONT = ("Sitka Heading", "Georgia")
QUOTE_FONT = ("Sitka Text", "Georgia")
CODE_FONT = ("Consolas", "Menlo")
ICON_FONT = ("Segoe UI Symbol", "Apple Symbols")
FONT_SIZE = 11
HEADING_SIZES = {"h1": 24, "h2": 17, "h3": 13}

PAGE_WIDTH = 760       # geniş pencerede sayfa ortalanır, satırlar daha fazla uzamaz
PAGE_TOP = 40
# B'nin pencereleri
SIDEBAR_WIDTH = 240
PATH_HEIGHT = 36       # editörün üstündeki sayfa yolu ve düğmeler
QUICK_WIDTH = 480      # Ctrl+K penceresi
GAP = 8                # bileşenler arası boşluk

LIGHT = {
    "back": "#FBFDFD", "text": "#1C2B3A", "faint": "#667480", "accent": "#0E8C93", "select": "#CBE6EE",
    "code": "#E9F3F4", "inline": "#C8402F", "quote": "#C8402F", "line": "#CFDDE0", "hover": "#DDEFF0",
    "side": "#17375E", "side_text": "#C9D8E6", "side_select": "#2F6299", "side_text_select": "#FFFFFF",
    "search": "#FBFDFD", "search_text": "#1C2B3A", "button": "#DDEFF0", "button_text": "#1C2B3A",
    "column": "#E9F3F4", "card": "#FFFFFF", "card_text": "#1C2B3A", "drop": "#BFE3E5",
    "gray": "#787774", "brown": "#9F6B53", "orange": "#D9730D", "yellow": "#CB912F", "green": "#448361",
    "blue": "#337EA9", "purple": "#9065B0", "pink": "#C14C8A", "red": "#D44C47",
    "gray_back": "#F1F1EF", "brown_back": "#F4EEEE", "orange_back": "#FBECDD", "yellow_back": "#FBF3DB",
    "green_back": "#EDF3EC", "blue_back": "#E7F3F8", "purple_back": "#F6F3F9", "pink_back": "#FAF1F5",
    "red_back": "#FDEBEC",
}
DARK = {
    "back": "#101A26", "text": "#DCE6EC", "faint": "#8193A1", "accent": "#3DB8BC", "select": "#1A3F50",
    "code": "#182736", "inline": "#E8705F", "quote": "#E8705F", "line": "#2A3C4D", "hover": "#1D3A47",
    "side": "#0B131D", "side_text": "#A9BBC9", "side_select": "#1B3350", "side_text_select": "#FFFFFF",
    "search": "#C9D8E6", "search_text": "#101A26", "button": "#1D3A47", "button_text": "#DCE6EC",
    "column": "#182736", "card": "#22354A", "card_text": "#DCE6EC", "drop": "#1A4A55",
    "gray": "#9B9B9B", "brown": "#BA856F", "orange": "#C77D48", "yellow": "#CA9849", "green": "#529E72",
    "blue": "#5E87C9", "purple": "#9D68D3", "pink": "#D15796", "red": "#DF5452",
    "gray_back": "#2F2F2F", "brown_back": "#4A3228", "orange_back": "#5C3B23", "yellow_back": "#564328",
    "green_back": "#243D30", "blue_back": "#143A4E", "purple_back": "#3C2D49", "pink_back": "#4E2C3C",
    "red_back": "#522E2A",
}
COLOR_NAMES = [
    ("Gri", "gray"), ("Kahverengi", "brown"), ("Turuncu", "orange"), ("Sarı", "yellow"), ("Yeşil", "green"),
    ("Mavi", "blue"), ("Mor", "purple"), ("Pembe", "pink"), ("Kırmızı", "red"),
]


@cache
def face(names):
    """Adlardan bu bilgisayarda bulunan ilki; hiçbiri yoksa boş metin, yani sistemin kendi yazı tipi."""
    return next((name for name in names if wx.FontEnumerator.IsValidFacename(name)), "")


def color_scrollbar(window, theme):
    """Kaydırma çubuğunu ve açılır kutuyu (wx.Choice) Windows çizer; renkleri yalnızca Windows'un kendi temasıyla değişir."""
    if sys.platform == "win32":
        dark = "DarkMode_CFD" if isinstance(window, wx.Choice) else "DarkMode_Explorer"
        name = dark if theme is DARK else "Explorer"
        ctypes.windll.uxtheme.SetWindowTheme(ctypes.c_void_p(window.GetHandle()), name, None)
