import wx

from core.store import StoreError
from ui.dialogs import ask, show_error
from ui.menu import show_menu
from ui.page_list import PageList
from ui.theme import DARK as theme
from ui.theme import GAP, ROW_HEIGHT, SIDEBAR_WIDTH
from ui.trash_dialog import TrashDialog
from ui.widgets import FlatButton, draw_round, draw_text, ui_font

NAME = "Notion Klon"


class Workspace(wx.Panel):
    """En üstteki satırın solu: harf kutusu ve programın adı."""

    def __init__(self, parent):
        super().__init__(parent, size=(-1, ROW_HEIGHT))
        self.SetBackgroundStyle(wx.BG_STYLE_PAINT)
        self.Bind(wx.EVT_PAINT, self.on_paint)

    def on_paint(self, event):
        dc = wx.AutoBufferedPaintDC(self)
        dc.SetBackground(wx.Brush(theme["side"]))
        dc.Clear()
        width, height = self.GetClientSize()
        box = wx.Rect(8, (height - 20) // 2, 20, 20)
        draw_round(dc, box, 4, theme["gray_back"])
        dc.SetFont(ui_font(9, 600))
        dc.SetTextForeground(theme["side_text"])
        draw_text(dc, NAME[0], box, wx.ALIGN_CENTRE_HORIZONTAL)
        dc.SetFont(ui_font(weight=600))
        dc.SetTextForeground(theme["side_text_select"])
        draw_text(dc, NAME, wx.Rect(36, 0, width - 36, height))


class Sidebar(wx.Panel):
    def __init__(self, parent, store, frame):
        """frame: ana pencere; sayfa açma, kaydetme ve yenileme işlevleri kullanılır."""
        super().__init__(parent, size=(SIDEBAR_WIDTH, -1))
        self.SetBackgroundColour(theme["side"])
        self.store = store
        self.frame = frame

        top = wx.BoxSizer(wx.HORIZONTAL)
        top.Add(Workspace(self), 1, wx.ALIGN_CENTRE_VERTICAL)
        top.Add(self.button("", "left", frame.toggle_sidebar, "Kenar çubuğunu gizle (Ctrl+\\)"))
        top.Add(self.button("", "edit", self.add_page, "Yeni sayfa (Ctrl+N)"))
        search = self.button("Ara", "search", frame.open_search, "Sayfalarda ara (Ctrl+K)")
        trash = self.button("Çöp kutusu", "trash", self.open_trash)
        self.list = PageList(self, self)

        sizer = wx.BoxSizer(wx.VERTICAL)
        sizer.Add(top, 0, wx.EXPAND | wx.ALL, GAP)
        sizer.Add(search, 0, wx.EXPAND | wx.LEFT | wx.RIGHT, GAP)
        sizer.AddSpacer(GAP)
        sizer.Add(self.list, 1, wx.EXPAND)
        sizer.Add(trash, 0, wx.EXPAND | wx.ALL, GAP)
        self.SetSizer(sizer)

    def button(self, label, icon, action, tip=""):
        button = FlatButton(self, label, icon)
        button.color = "side_text"
        button.set_theme(theme, "side")
        button.SetToolTip(tip)
        button.Bind(wx.EVT_BUTTON, lambda event: action())
        return button

    def refresh(self):
        pages = self.store.pages()
        databases = {row[0] for row in pages if self.frame.is_database(row[0])}
        self.list.show_pages(pages, self.store.favorites(), databases)

    def change(self, action, *values):
        """Açık sayfayı kaydeder, Store işlemini yapar ve listeyi yeniler. Hata olursa söyler ve None döndürür."""
        if not self.frame.save_now():
            return None
        try:
            result = action(*values)
        except (StoreError, ValueError) as err:
            show_error(self, f"İşlem yapılamadı: {err}")
            return None
        self.frame.pages_changed()
        return result

    # --- Sayfa işlemleri; PageList, üst çubuk ve kısayollar bunları çağırır ---

    def open_page(self, page_id):
        self.frame.open_page(page_id)

    def add_page(self, parent_id=None):
        page_id = self.change(self.store.add_page, parent_id, "")
        if page_id is not None:
            self.frame.open_page(page_id)
            self.frame.focus_title()

    def rename_page(self, page_id, title):
        self.change(self.store.rename_page, page_id, title)

    def move_page(self, page_id, parent_id, *before):
        self.change(self.store.move_page, page_id, parent_id, *before)

    def duplicate_page(self, page_id):
        copy = self.change(self.copy_page, page_id)
        if copy is not None:
            self.frame.open_page(copy)

    def copy_page(self, page_id):
        """Kopyayı aslının hemen altına koyar."""
        parent = self.list.parents[page_id]
        siblings = self.list.children[parent]
        copy = self.store.duplicate_page(page_id)
        self.frame.database_view.data.copy(page_id, copy)
        below = siblings[siblings.index(page_id) + 1:]
        if below:
            self.store.move_page(copy, parent, below[0])
        return copy

    def toggle_favorite(self, page_id):
        self.change(self.store.set_favorite, page_id, page_id not in self.list.favorites)

    def delete_page(self, page_id, confirm=False):
        """Menüden silerken sorulmaz, sayfa çöp kutusundan döner; Delete tuşuna yanlışlıkla basılabildiği için sorulur."""
        title = self.list.titles[page_id].strip() or "Adsız"
        message = f"'{title}' ve varsa iç sayfaları çöp kutusuna taşınsın mı?"
        if not confirm or ask(self, message, "Çöp kutusuna taşı"):
            self.change(self.store.trash_page, page_id)

    def page_menu(self, page_id):
        favorite = page_id in self.list.favorites
        show_menu(self, [
            ("Favorilerden çıkar" if favorite else "Favorilere ekle", lambda: self.toggle_favorite(page_id),
             "star_on" if favorite else "star"),
            None,
            ("İç sayfa ekle", lambda: self.add_page(page_id), "add"),
            ("Çoğalt", lambda: self.duplicate_page(page_id), "copy"),
            ("Yeniden adlandır\tF2", lambda: self.list.edit_title(page_id), "edit"),
            None,
            ("Çöp kutusuna taşı\tDel", lambda: self.delete_page(page_id), "trash"),
        ])

    def open_trash(self):
        if not self.frame.save_now():
            return
        with TrashDialog(self.frame, self.store) as dialog:
            dialog.ShowModal()
            if dialog.changed:
                self.frame.pages_changed()
