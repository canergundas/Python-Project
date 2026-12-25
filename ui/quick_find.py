"""Ctrl+K penceresi: sayfa adında ve yazılarda arar, seçilen sayfayı açar."""
import wx

from core.store import StoreError
from ui.result_list import SearchPopup
from ui.theme import QUICK_WIDTH

HEIGHT = 460


class QuickFind(SearchPopup):
    def __init__(self, parent, store, page_list, recent):
        """page_list: sayfaların adını, üst sayfasını ve simgesini bilen PageList; recent: son açılan sayfaların id'leri."""
        super().__init__(parent, "Ara", "Sayfalarda ara…", (QUICK_WIDTH, HEIGHT), font_size=13.5)
        self.store, self.page_list, self.recent = store, page_list, recent
        self.page_id = None    # seçilen sayfa
        area = parent.GetScreenRect()
        self.SetPosition((area.x + (area.width - QUICK_WIDTH) // 2, area.y + area.height // 8))
        self.search()

    def search(self):
        query = self.box.GetValue().strip()
        try:
            ids = [id for id, title in self.store.search(query)] if query else self.recent
        except StoreError as err:
            self.show_pages([], f"Arama yapılamadı: {err}")
            return
        titles, parents = self.page_list.titles, self.page_list.parents
        pages = [(id, titles[id], (titles[parents[id]].strip() or "Adsız") if parents[id] else "",
                  "database" if id in self.page_list.databases else "page") for id in ids]
        self.show_pages(pages, "Sonuç yok" if not pages else "" if query else "Son açılanlar")

    def pick(self, page_id):
        self.page_id = page_id
        self.EndModal(wx.ID_OK)
