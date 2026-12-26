"""The Ctrl+K window: searches titles and text, and opens the chosen page."""

import wx

from core.links import fold
from core.store import StoreError
from ui.result_list import SearchPopup
from ui.theme import QUICK_WIDTH, px

HEIGHT = px(460)


class QuickFind(SearchPopup):
    def __init__(self, parent, store, page_list, locks=None):
        """page_list: the PageList, which knows the parents and icons of the pages."""
        super().__init__(parent, "Search", "Search pages…", (QUICK_WIDTH, HEIGHT), font_size=13.5)
        self.store, self.page_list, self.locks = store, page_list, locks
        self.page_id = None  # the chosen page
        area = parent.GetScreenRect()
        self.SetPosition((area.x + (area.width - QUICK_WIDTH) // 2, area.y + area.height // 8))
        self.search()

    def search(self):
        query = self.box.GetValue().strip()
        try:
            found = (
                self.store.find(query)
                if query
                else [(page_id, title, "", "") for page_id, title in self.store.recent()]
            )
        except StoreError as err:
            self.show_pages([], f"Could not search: {err}")
            return
        if query and self.locks is not None:
            folded = fold(query)
            filtered = []
            for page_id, title, line, edited in found:
                if self.locks.locked_ancestor(page_id) is not None:
                    if folded not in fold(title):
                        continue
                    line = ""
                filtered.append((page_id, title, line, edited))
            found = filtered
        pages = [
            (page_id, title, line or self.parent_title(page_id), self.page_list.icon(page_id))
            for page_id, title, line, edited in found
        ]
        self.show_pages(pages, "No results" if not pages else "" if query else "Recent")

    def parent_title(self, page_id):
        parent = self.page_list.parents[page_id]
        return (self.page_list.titles[parent].strip() or "Untitled") if parent else ""

    def pick(self, page_id):
        self.page_id = page_id
        self.EndModal(wx.ID_OK)
