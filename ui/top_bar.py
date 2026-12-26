"""Sayfanın üstündeki çubuk: solda sayfa yolu, sağda kayıt hatası, yıldız ve "⋯"."""
import wx

from ui.theme import THEME as theme
from ui.theme import PATH_HEIGHT, px
from ui.widgets import FlatButton, ui_font

LONGEST = 24    # yoldaki bir ad en çok bu kadar harf görünür


def shorten(title):
    title = title.strip() or "Adsız"
    return title if len(title) <= LONGEST else title[:LONGEST - 1] + "…"


class TopBar(wx.Panel):
    def __init__(self, parent, frame):
        """frame: ana pencere; open_page, go, toggle_sidebar, toggle_favorite ve page_menu.show kullanılır."""
        super().__init__(parent, size=(-1, PATH_HEIGHT))
        self.SetBackgroundColour(theme["back"])
        self.frame = frame
        self.show_sidebar = self.button("", "right", frame.toggle_sidebar, "Kenar çubuğunu göster (Ctrl+\\)")
        self.show_sidebar.Hide()
        self.back = self.button("", "back", lambda: frame.go(-1), "Geri (Alt+Sol)")
        self.forward = self.button("", "forward", lambda: frame.go(1), "İleri (Alt+Sağ)")
        path_panel = wx.Panel(self)
        path_panel.SetBackgroundColour(theme["back"])
        self.path = wx.BoxSizer(wx.HORIZONTAL)
        path_panel.SetSizer(self.path)
        self.error = wx.StaticText(self)
        self.error.SetFont(ui_font())
        self.error.SetForegroundColour(theme["red"])
        self.star = self.button("", "star", frame.toggle_favorite, "Favorilere ekle ya da çıkar")
        self.more = self.button("", "more", frame.page_menu.show, "Sayfa menüsü")

        sizer = wx.BoxSizer(wx.HORIZONTAL)
        for window in (self.show_sidebar, self.back, self.forward):
            sizer.Add(window, 0, wx.ALIGN_CENTRE_VERTICAL | wx.LEFT, px(8))
        sizer.Add(path_panel, 1, wx.ALIGN_CENTRE_VERTICAL | wx.LEFT, px(8))
        # Dar pencerede yolun sonu kesilir; hata yazısı ve düğmeler hep görünür
        sizer.SetItemMinSize(path_panel, 0, px(28))
        for window in (self.error, self.star, self.more):
            sizer.Add(window, 0, wx.ALIGN_CENTRE_VERTICAL | wx.RIGHT, px(8))
        self.SetSizer(sizer)

    def button(self, label, icon, action, tip="", parent=None):
        button = FlatButton(parent or self, label, icon)
        button.color = "text"
        button.SetToolTip(tip)
        button.Bind(wx.EVT_BUTTON, lambda event: action())
        return button

    def show_page(self, pages, favorite):
        """pages: en üstten açık sayfaya kadar (id, ad, simge) listesi; sayfa yoksa boş."""
        if len(pages) > 3:    # Notion gibi: uzun yolun ortası "…" olur ve gizlenen son sayfayı açar
            pages = [pages[0], (pages[-3][0], "…", ""), *pages[-2:]]
        panel = self.path.GetContainingWindow()
        self.Freeze()
        self.path.Clear(delete_windows=True)
        for n, (id, title, icon) in enumerate(pages):
            if n:
                slash = wx.StaticText(panel, label="/")
                slash.SetFont(ui_font())
                slash.SetForegroundColour(theme["faint"])
                self.path.Add(slash, 0, wx.ALIGN_CENTRE_VERTICAL)
            # CallAfter: yeni sayfa açılınca tıklanan düğme silinir, önce kendi olayı bitsin
            button = self.button(shorten(title), icon, lambda id=id: wx.CallAfter(self.frame.open_page, id), parent=panel)
            self.path.Add(button, 0, wx.ALIGN_CENTRE_VERTICAL)
        self.star.icon = "star_on" if favorite else "star"
        self.star.color = "yellow" if favorite else "text"
        for button in (self.star, self.more):
            button.Show(bool(pages))
            button.Refresh()
        self.Layout()
        panel.Layout()
        self.Thaw()

    def set_error(self, message):
        if message != self.error.GetLabel():
            self.error.SetLabel(message)
            self.Layout()
