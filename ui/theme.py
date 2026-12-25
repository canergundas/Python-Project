"""Programın görünüşü: "Çini" renkleri, yazı tipleri ve ölçüler. Bütün pencereler buradan alır."""
import ctypes
import sys

BODY_FONT = "Segoe UI"
HEADING_FONT = "Sitka Heading"
QUOTE_FONT = "Sitka Text"
CODE_FONT = "Consolas"
ICON_FONT = "Segoe UI Symbol"
FONT_SIZE = 11
HEADING_SIZES = {"h1": 24, "h2": 17, "h3": 13}

PAGE_WIDTH = 760       # geniş pencerede sayfa ortalanır, satırlar daha fazla uzamaz
PAGE_TOP = 40
SIDEBAR_WIDTH = 230    # kenar çubuğu (B)
SIDEBAR_ROW = 32

LIGHT = {
    "back": "#FBFDFD", "text": "#1C2B3A", "faint": "#667480", "accent": "#0E8C93", "select": "#CBE6EE",
    "code": "#E9F3F4", "inline": "#C8402F", "quote": "#C8402F", "line": "#CFDDE0", "hover": "#DDEFF0",
    "side": "#17375E", "side_select": "#24507F", "side_text": "#C9D8E6", "side_text_select": "#FFFFFF",
    "gray": "#787774", "brown": "#9F6B53", "orange": "#D9730D", "yellow": "#CB912F", "green": "#448361",
    "blue": "#337EA9", "purple": "#9065B0", "pink": "#C14C8A", "red": "#D44C47",
    "gray_back": "#F1F1EF", "brown_back": "#F4EEEE", "orange_back": "#FBECDD", "yellow_back": "#FBF3DB",
    "green_back": "#EDF3EC", "blue_back": "#E7F3F8", "purple_back": "#F6F3F9", "pink_back": "#FAF1F5",
    "red_back": "#FDEBEC",
}
DARK = {
    "back": "#101A26", "text": "#DCE6EC", "faint": "#8193A1", "accent": "#3DB8BC", "select": "#1A3F50",
    "code": "#182736", "inline": "#E8705F", "quote": "#E8705F", "line": "#2A3C4D", "hover": "#1D3A47",
    "side": "#0B131D", "side_select": "#1B3350", "side_text": "#A9BBC9", "side_text_select": "#FFFFFF",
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


def color_scrollbar(window, theme):
    """Kaydırma çubuğunu Windows çizer; rengi yalnızca Windows'un kendi temasıyla değişir."""
    if sys.platform == "win32":
        name = "DarkMode_Explorer" if theme is DARK else "Explorer"
        ctypes.windll.uxtheme.SetWindowTheme(ctypes.c_void_p(window.GetHandle()), name, None)
