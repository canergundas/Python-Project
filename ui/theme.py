"""Programın görünüşü: Notion'un renkleri, yazı tipleri ve ölçüleri. Bütün pencereler buradan alır."""
import ctypes
import sys
from functools import cache

import wx

# Ekran ölçeği: Windows'ta %125 için 1,25. Mac ölçeklemeyi kendisi yapar.
SCALE = ctypes.windll.user32.GetDpiForSystem() / 96 if sys.platform == "win32" else 1


def px(size):
    """%100 ölçekteki piksel ölçüsünü ekranın ölçeğine çevirir. Yazıların boyu punto olduğu için kendiliğinden büyür."""
    return round(size * SCALE)


# (Windows'ta, Mac'te ya da ilki yoksa); face() bilgisayarda bulunanı seçer
BODY_FONT = ("Segoe UI", "Helvetica Neue")
HEADING_FONT = ("Segoe UI Semibold", "Helvetica Neue")    # metin kutusu 600 kalınlığını ancak ayrı yazı tipiyle gösterir
CODE_FONT = ("Consolas", "Menlo", "DejaVu Sans Mono")
SERIF_FONT = ("Georgia",)
ICON_FONT = ("Segoe UI Symbol", "Apple Symbols")
EMOJI_FONT = ("Segoe UI Emoji", "Apple Color Emoji")
LINE_ICONS = ("Segoe MDL2 Assets",)    # Windows 10 ve 11'in ince çizgili simgeleri
# Notion ölçüleri piksel verir: 16 piksel 12 puntodur
FONT_SIZE = 12
TITLE_SIZE = 30        # sayfa adı
HEADING_SIZES = {"h1": 22.5, "h2": 18, "h3": 15}
HEADING_WEIGHT = 600
UI_SIZE = 10.5         # kenar çubuğu, menüler, üst çubuk

PAGE_FONTS = {"serif": SERIF_FONT, "mono": CODE_FONT}    # sayfanın "⋯" menüsünden seçilen yazı tipi
SMALL = 0.875          # "Küçük yazı" açıkken bütün yazıların oranı
PAGE_WIDTH = px(708)       # geniş pencerede sayfa ortalanır, satırlar daha fazla uzamaz
PAGE_TOP = px(60)
HANDLES_WIDTH = px(48)     # sayfanın solundaki "+" ve tutamak
SIDEBAR_WIDTH = px(240)
ROW_HEIGHT = px(30)        # kenar çubuğu ve menü satırları
PATH_HEIGHT = px(44)       # üst çubuk
QUICK_WIDTH = px(600)      # Ctrl+K penceresi
GAP = px(8)                # bileşenler arası boşluk

# Koyu renkler Notion'un kendi sayfasındaki renk değişkenlerinden okundu.
DARK = {
    "back": "#191919", "text": "#F0EFED", "soft": "#ADA9A3", "faint": "#7D7A75", "accent": "#2383E2", "select": "#213041",
    "code": "#202020", "inline": "#EB5757", "inline_back": "#292928", "quote": "#F0EFED", "line": "#383836", "hover": "#2C2C2B",
    "side": "#202020", "side_text": "#ADA9A3", "side_select": "#2C2C2B", "side_text_select": "#F0EFED",
    "popup": "#252525", "search": "#2C2C2B", "search_text": "#F0EFED", "button": "#2C2C2B", "button_text": "#F0EFED",
    "column": "#191919", "card": "#202020", "card_text": "#F0EFED", "drop": "#213041",
    "gray": "#7D7A75", "brown": "#9F765A", "orange": "#D27B2D", "yellow": "#CB9434", "green": "#50946E",
    "blue": "#387DC9", "purple": "#9A6BB4", "pink": "#C14C8A", "red": "#CF5148",
    "gray_back": "#383836", "brown_back": "#45362D", "orange_back": "#53361F", "yellow_back": "#504425", "green_back": "#263D30",
    "blue_back": "#233850", "purple_back": "#3C2D47", "pink_back": "#4E2B3C", "red_back": "#502C29",
}
LIGHT = {
    "back": "#FFFFFF", "text": "#37352F", "soft": "#5F5E5B", "faint": "#91918E", "accent": "#2383E2", "select": "#D3E7F9",
    "code": "#F7F6F3", "inline": "#EB5757", "inline_back": "#EDECEA", "quote": "#37352F", "line": "#E3E2E0", "hover": "#EFEFED",
    "side": "#F7F7F5", "side_text": "#5F5E5B", "side_select": "#EFEFED", "side_text_select": "#37352F",
    "popup": "#FFFFFF", "search": "#EFEFED", "search_text": "#37352F", "button": "#EFEFED", "button_text": "#37352F",
    "column": "#FFFFFF", "card": "#FFFFFF", "card_text": "#37352F", "drop": "#D3E7F9",
    "gray": "#787774", "brown": "#9F6B53", "orange": "#D9730D", "yellow": "#CB912F", "green": "#448361",
    "blue": "#337EA9", "purple": "#9065B0", "pink": "#C14C8A", "red": "#D44C47",
    "gray_back": "#F1F1EF", "brown_back": "#F4EEEE", "orange_back": "#FBECDD", "yellow_back": "#FBF3DB", "green_back": "#EDF3EC",
    "blue_back": "#E7F3F8", "purple_back": "#F6F3F9", "pink_back": "#FAF1F5", "red_back": "#FDEBEC",
}
THEME = dict(DARK)    # programın şu anki renkleri; bütün pencereler bunu okur
# (LINE_ICONS yazı tipindeki simge, o yazı tipi yoksa ICON_FONT ile çizilecek karakter)
ICONS = {
    "page": ("\uE8A5", "📄"), "database": ("\uE80A", "▦"), "search": ("\uE721", "⌕"), "home": ("\uE80F", "⌂"),
    "add": ("\uE710", "+"), "more": ("\uE712", "⋯"), "trash": ("\uE74D", "🗑"), "star": ("\uE734", "☆"),
    "star_on": ("\uE735", "★"), "history": ("\uE81C", "◷"), "right": ("\uE76C", "›"), "down": ("\uE70D", "⌄"),
    "left": ("\uE76B", "‹"), "hide": ("\uE8A0", "«"), "back": ("\uE72B", "←"), "forward": ("\uE72A", "→"),
    "settings": ("\uE713", "⚙"), "link": ("\uE71B", "↗"), "sun": ("\uE706", "☀"), "close": ("\uE711", "×"),
    "smile": ("\uE76E", "☺"), "picture": ("\uEB9F", "▨"), "font": ("\uE8D2", "A"), "small": ("\uE8E7", "a"), "wide": ("\uE740", "↔"),
    "theme": ("\uE708", "☾"), "edit": ("\uE70F", "✎"),
    "turn": ("\uE8AB", "⇄"), "color": ("\uE790", "A"), "copy": ("\uE8C8", "⧉"), "import": ("\uE896", "↓"), "export": ("\uE898", "↑"),
}
COLOR_NAMES = [
    ("Gri", "gray"), ("Kahverengi", "brown"), ("Turuncu", "orange"), ("Sarı", "yellow"), ("Yeşil", "green"),
    ("Mavi", "blue"), ("Mor", "purple"), ("Pembe", "pink"), ("Kırmızı", "red"),
]


@cache
def face(names):
    """Adlardan bu bilgisayarda bulunan ilki; hiçbiri yoksa boş metin, yani sistemin kendi yazı tipi."""
    return next((name for name in names if wx.FontEnumerator.IsValidFacename(name)), "")


def icon(name):
    return ICONS[name][0 if face(LINE_ICONS) else 1]


def icon_font(size=UI_SIZE):
    return wx.Font(wx.FontInfo(size).FaceName(face(LINE_ICONS) or face(ICON_FONT)))


def use_theme(name):
    """THEME'i değiştirir; açık pencereler yeniden kurulunca yeni renkleri alır."""
    THEME.update(LIGHT if name == "light" else DARK)


def color_title_bar(window):
    if sys.platform == "win32":
        dark = ctypes.c_int(THEME["back"] == DARK["back"])    # 20: DWMWA_USE_IMMERSIVE_DARK_MODE
        ctypes.windll.dwmapi.DwmSetWindowAttribute(ctypes.c_void_p(window.GetHandle()), 20, ctypes.byref(dark), 4)


def round_corners(window):
    """Windows 11 çerçevesiz pencerenin köşelerini yuvarlatır ve gölge verir; Windows 10 bu isteği yok sayar."""
    if sys.platform == "win32":
        corner = ctypes.c_int(2)    # DWMWCP_ROUND
        ctypes.windll.dwmapi.DwmSetWindowAttribute(ctypes.c_void_p(window.GetHandle()), 33, ctypes.byref(corner), 4)


def color_scrollbar(window, theme):
    """Kaydırma çubuğunu ve açılır kutuyu (wx.Choice) Windows çizer; renkleri yalnızca Windows'un kendi temasıyla değişir."""
    if sys.platform == "win32":
        dark = "DarkMode_CFD" if isinstance(window, wx.Choice) else "DarkMode_Explorer"
        name = dark if theme["back"] == DARK["back"] else "Explorer"
        ctypes.windll.uxtheme.SetWindowTheme(ctypes.c_void_p(window.GetHandle()), name, None)
