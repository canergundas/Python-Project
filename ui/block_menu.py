"""⋮⋮ tutamağına tıklayınca açılan menü."""
import wx

from ui.slash_menu import TYPES
from ui.theme import COLOR_NAMES


class BlockMenu(wx.Menu):
    def __init__(self, count, on_type, on_color, on_duplicate, on_delete):
        super().__init__()
        types, colors = wx.Menu(), wx.Menu()
        for name, type in TYPES[:-1]:    # ayracın yazısı olmaz, yazılı blok ona çevrilmez
            self.add(types, name, on_type, type)
        self.add(colors, "Varsayılan", on_color, "")
        for name, color in COLOR_NAMES:
            self.add(colors, name + " yazı", on_color, color)
        for name, color in COLOR_NAMES:
            self.add(colors, name + " arka plan", on_color, color + "_back")
        self.AppendSubMenu(types, "Türe çevir")
        self.AppendSubMenu(colors, "Renk")
        self.add(self, "Çoğalt\tCtrl+D", on_duplicate)
        self.add(self, "Sil\tDel", on_delete)
        self.AppendSeparator()
        self.Append(wx.ID_ANY, "{} kelime, {} karakter".format(*count)).Enable(False)

    def add(self, menu, label, action, *values):
        item = menu.Append(wx.ID_ANY, label)
        self.Bind(wx.EVT_MENU, lambda event: action(*values), item)
