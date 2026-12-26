"""Çöp kutusu: sayfa geri yüklenir ya da kalıcı olarak silinir."""
import wx

from core.links import fold
from core.store import StoreError
from ui.theme import px
from ui.dialogs import ask, show_error
from ui.result_list import SearchPopup

SIZE = (px(420), px(460))


class TrashDialog(SearchPopup):
    def __init__(self, parent, store):
        buttons = [("history", self.restore), ("trash", self.delete)]
        super().__init__(parent, "Çöp kutusu", "Çöp kutusunda ara…", SIZE, buttons)
        self.store = store
        self.changed = False
        area = parent.GetClientRect()
        corner = parent.ClientToScreen((area.x + px(12), area.y + area.height - SIZE[1] - px(48)))    # "Çöp kutusu"nun üstü
        self.SetPosition((corner[0], max(corner[1], parent.ClientToScreen((0, 0))[1])))
        self.search()

    def search(self):
        rows, icons = self.store.trashed_pages(), self.store.icons()
        titles = {id: title.strip() or "Adsız" for id, parent, title in rows + [row[:3] for row in self.store.pages()]}
        query = fold(self.box.GetValue().strip())
        pages = [(id, title, titles.get(parent, ""), icons.get(id, "page")) for id, parent, title in rows if query in fold(titles[id])]
        self.show_pages(pages, "Enter geri yükler, Delete kalıcı siler" if pages else "Sonuç yok" if query else "Çöp kutusu boş")

    def pick(self, page_id):
        self.restore(page_id)

    def on_row_click(self, page_id):
        pass    # yanlışlıkla geri yüklenmesin; bunun için satırın düğmesi ve Enter var

    def on_key(self, event):
        if event.GetKeyCode() == wx.WXK_DELETE and self.box.GetInsertionPoint() == self.box.GetLastPosition():
            if self.list.selected_id() is not None:
                self.delete(self.list.selected_id())
        else:
            super().on_key(event)

    def change(self, action, page_id):
        try:
            action(page_id)
        except StoreError as err:
            show_error(self, f"İşlem yapılamadı: {err}")
            return
        self.changed = True
        self.search()

    def restore(self, page_id):
        self.change(self.store.restore_page, page_id)

    def delete(self, page_id):
        if ask(self, "Bu sayfa ve iç sayfaları kalıcı olarak silinsin mi?\nBu işlem geri alınamaz.", "Kalıcı sil"):
            self.change(self.store.delete_page, page_id)
