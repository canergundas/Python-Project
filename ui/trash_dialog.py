"""The trash: pages are restored or deleted permanently."""

import wx

from core.links import fold
from core.store import StoreError
from ui.dialogs import ask, show_error
from ui.result_list import SearchPopup
from ui.theme import px

SIZE = (px(420), px(460))


class TrashDialog(SearchPopup):
    def __init__(self, parent, store):
        buttons = [("history", self.restore), ("trash", self.delete)]
        super().__init__(parent, "Trash", "Search trash…", SIZE, buttons)
        self.store = store
        self.changed = False
        area = parent.GetClientRect()
        # Above "Trash"
        corner = parent.ClientToScreen((area.x + px(12), area.y + area.height - SIZE[1] - px(48)))
        self.SetPosition((corner[0], max(corner[1], parent.ClientToScreen((0, 0))[1])))
        self.search()

    def search(self):
        rows, icons = self.store.trashed_pages(), self.store.icons()
        titles = {
            page_id: title.strip() or "Untitled"
            for page_id, parent, title in rows + [row[:3] for row in self.store.pages()]
        }
        query = fold(self.box.GetValue().strip())
        pages = [
            (page_id, title, titles.get(parent, ""), icons.get(page_id, "page"))
            for page_id, parent, title in rows
            if query in fold(titles[page_id])
        ]
        self.show_pages(
            pages,
            "Enter restores, Delete deletes permanently"
            if pages
            else "No results"
            if query
            else "The trash is empty",
        )

    def pick(self, page_id):
        self.restore(page_id)

    def on_row_click(self, page_id):
        pass  # must not be restored by accident; the row's button and Enter are for that

    def on_key(self, event):
        if (
            event.GetKeyCode() == wx.WXK_DELETE
            and self.box.GetInsertionPoint() == self.box.GetLastPosition()
        ):
            if self.list.selected_id() is not None:
                self.delete(self.list.selected_id())
        else:
            super().on_key(event)

    def change(self, action, page_id):
        try:
            action(page_id)
        except StoreError as err:
            show_error(self, f"The operation failed: {err}")
            return
        self.changed = True
        self.search()

    def restore(self, page_id):
        self.change(self.store.restore_page, page_id)

    def delete(self, page_id):
        if ask(
            self,
            "Permanently delete this page and the pages inside it?\nThis cannot be undone.",
            "Delete permanently",
        ):
            self.change(self.store.delete_page, page_id)
