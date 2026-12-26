"""Ctrl+K penceresi: sayfa adında ve yazılarda arar, seçilen sayfayı açar."""
import wx

from core.store import StoreError
from ui.result_list import SearchPopup
from ui.theme import QUICK_WIDTH, px

HEIGHT = px(460)


class QuickFind(SearchPopup):
    def __init__(self, parent, store, page_list):
        """page_list: sayfaların üst sayfasını ve simgesini bilen PageList."""
        super().__init__(parent, "Ara", "Sayfalarda ara…", (QUICK_WIDTH, HEIGHT), font_size=13.5)
        self.store, self.page_list = store, page_list
        self.page_id = None    # seçilen sayfa
        area = parent.GetScreenRect()
        self.SetPosition((area.x + (area.width - QUICK_WIDTH) // 2, area.y + area.height // 8))
        self.search()

    def search(self):
        query = self.box.GetValue().strip()
        try:
            found = self.store.find(query) if query else [(id, title, "", "") for id, title in self.store.recent()]
        except StoreError as err:
            self.show_pages([], f"Arama yapılamadı: {err}")
            return
        pages = [(id, title, line or self.parent_title(id), self.page_list.icon(id)) for id, title, line, edited in found]
        self.show_pages(pages, "Sonuç yok" if not pages else "" if query else "Son açılanlar")

    def parent_title(self, id):
        parent = self.page_list.parents[id]
        return (self.page_list.titles[parent].strip() or "Adsız") if parent else ""

    def pick(self, page_id):
        self.page_id = page_id
        self.EndModal(wx.ID_OK)
