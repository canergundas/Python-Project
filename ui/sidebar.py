import wx

from core.store import StoreError


def _label(title):
    return title.strip() or "Adsız"


class TrashDialog(wx.Dialog):
    def __init__(self, parent, store):
        super().__init__(parent, title="Çöp Kutusu", size=(420, 340))
        self.store = store
        self.changed = False
        self._ids = []

        self.listbox = wx.ListBox(self)
        btn_restore = wx.Button(self, label="Geri Yükle")
        btn_delete = wx.Button(self, label="Kalıcı Sil")
        btn_close = wx.Button(self, wx.ID_CLOSE, label="Kapat")

        btn_restore.Bind(wx.EVT_BUTTON, self._on_restore)
        btn_delete.Bind(wx.EVT_BUTTON, self._on_permanent_delete)
        btn_close.Bind(wx.EVT_BUTTON, lambda e: self.EndModal(wx.ID_OK))

        buttons = wx.BoxSizer(wx.HORIZONTAL)
        buttons.Add(btn_restore, 0, wx.RIGHT, 6)
        buttons.Add(btn_delete, 0)
        buttons.AddStretchSpacer()
        buttons.Add(btn_close, 0)

        sizer = wx.BoxSizer(wx.VERTICAL)
        sizer.Add(self.listbox, 1, wx.EXPAND | wx.ALL, 8)
        sizer.Add(buttons, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 8)
        self.SetSizer(sizer)

        self._reload()

    def _reload(self):
        rows = self.store.trashed_pages()
        self._ids = [pid for pid, _, _ in rows]
        self.listbox.Set([_label(title) for _, _, title in rows])

    def _selected_id(self):
        idx = self.listbox.GetSelection()
        if idx == wx.NOT_FOUND or idx >= len(self._ids):
            return None
        return self._ids[idx]

    def _on_restore(self, event):
        page_id = self._selected_id()
        if page_id is None:
            return
        try:
            self.store.restore_page(page_id)
        except StoreError as err:
            wx.MessageBox(f"Geri yüklenemedi: {err}", "Veritabanı Hatası", wx.OK | wx.ICON_ERROR, self)
            return
        self.changed = True
        self._reload()

    def _on_permanent_delete(self, event):
        page_id = self._selected_id()
        if page_id is None:
            return
        answer = wx.MessageBox(
            "Bu sayfa ve alt sayfaları kalıcı olarak silinsin mi?\nBu işlem geri alınamaz.",
            "Kalıcı Sil",
            wx.YES_NO | wx.NO_DEFAULT | wx.ICON_WARNING,
            self,
        )
        if answer != wx.YES:
            return
        try:
            self.store.delete_page(page_id)
        except StoreError as err:
            wx.MessageBox(f"Kalıcı silinemedi: {err}", "Veritabanı Hatası", wx.OK | wx.ICON_ERROR, self)
            return
        self.changed = True
        self._reload()


class Sidebar(wx.Panel):
    def __init__(self, parent, store, on_open):
        super().__init__(parent)
        self.store = store
        self.on_open = on_open
        self.on_before_search = None
        self.on_title_change = None
        self._items = {}
        self._result_ids = []
        self._loading = False
        self._drag_page_id = None
        self._open_page_id = None

        self.search_box = wx.SearchCtrl(self, style=wx.TE_PROCESS_ENTER)
        self.search_box.SetDescriptiveText("Ara...")
        self.search_box.ShowCancelButton(True)
        self.search_box.Bind(wx.EVT_TEXT, self._on_search)
        self.search_box.Bind(wx.EVT_SEARCHCTRL_CANCEL_BTN, self._on_search_cancel)

        btn_add = wx.Button(self, label="+ Sayfa")
        btn_sub = wx.Button(self, label="+ Alt Sayfa")
        btn_rename = wx.Button(self, label="Adlandır")
        btn_delete = wx.Button(self, label="Sil")

        btn_add.Bind(wx.EVT_BUTTON, lambda e: self.add_page(None))
        btn_sub.Bind(wx.EVT_BUTTON, lambda e: self.add_page(self.selected_page_id()))
        btn_rename.Bind(wx.EVT_BUTTON, lambda e: self.rename_selected())
        btn_delete.Bind(wx.EVT_BUTTON, lambda e: self.delete_selected())

        buttons = wx.GridSizer(2, 2, 4, 4)
        for btn in (btn_add, btn_sub, btn_rename, btn_delete):
            buttons.Add(btn, 0, wx.EXPAND)

        style = (
            wx.TR_HIDE_ROOT
            | wx.TR_HAS_BUTTONS
            | wx.TR_LINES_AT_ROOT
            | wx.TR_SINGLE
        )
        self.tree = wx.TreeCtrl(self, style=style)
        self.root = self.tree.AddRoot("")
        self.tree.Bind(wx.EVT_TREE_SEL_CHANGED, self._on_select)
        self.tree.Bind(wx.EVT_TREE_ITEM_MENU, self._on_context_menu)
        self.tree.Bind(wx.EVT_TREE_BEGIN_DRAG, self._on_begin_drag)
        self.tree.Bind(wx.EVT_TREE_END_DRAG, self._on_end_drag)

        self.results = wx.ListBox(self)
        self.results.Hide()
        self.results.Bind(wx.EVT_LISTBOX, self._on_result_select)

        btn_trash = wx.Button(self, label="Çöp Kutusu")
        btn_trash.Bind(wx.EVT_BUTTON, lambda e: self.open_trash())

        sizer = wx.BoxSizer(wx.VERTICAL)
        sizer.Add(self.search_box, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.TOP, 6)
        sizer.Add(buttons, 0, wx.EXPAND | wx.ALL, 6)
        sizer.Add(self.tree, 1, wx.EXPAND | wx.LEFT | wx.RIGHT, 6)
        sizer.Add(self.results, 1, wx.EXPAND | wx.LEFT | wx.RIGHT, 6)
        sizer.Add(btn_trash, 0, wx.EXPAND | wx.ALL, 6)
        self.SetSizer(sizer)

    def focus_search(self):
        self.search_box.SetFocus()
        self.search_box.SelectAll()

    def selected_page_id(self):
        if self.results.IsShown():
            idx = self.results.GetSelection()
            if idx != wx.NOT_FOUND and idx < len(self._result_ids):
                return self._result_ids[idx]
            return None
        item = self.tree.GetSelection()
        if not item.IsOk() or item == self.root:
            return None
        return self.tree.GetItemData(item)

    def _open(self, page_id):
        self._open_page_id = page_id
        self.on_open(page_id)

    def _show_tree(self):
        if not self.tree.IsShown():
            self.results.Hide()
            self.tree.Show()
            self.Layout()

    def _show_results(self):
        if not self.results.IsShown():
            self.tree.Hide()
            self.results.Show()
            self.Layout()

    def refresh(self, select_id=None, notify=True):
        by_parent = {}
        for page_id, parent_id, title, _status in self.store.pages():
            by_parent.setdefault(parent_id, []).append((page_id, title))

        self._loading = True
        try:
            self.tree.DeleteChildren(self.root)
            self._items = {}
            self._populate(self.root, None, by_parent)

            if select_id in self._items:
                target_id = select_id
            elif self._open_page_id in self._items:
                target_id = self._open_page_id
            elif self._items:
                target_id = next(iter(self._items))
            else:
                target_id = None

            if target_id is not None:
                self.tree.SelectItem(self._items[target_id])
        finally:
            self._loading = False

        if notify and target_id != self._open_page_id:
            self._open(target_id)

    def select_page(self, page_id):
        self._open_page_id = page_id
        if page_id in self._items:
            self._loading = True
            try:
                self.tree.SelectItem(self._items[page_id])
            finally:
                self._loading = False

    def _populate(self, parent_item, parent_id, by_parent):
        for page_id, title in by_parent.get(parent_id, ()):
            item = self.tree.AppendItem(parent_item, _label(title))
            self.tree.SetItemData(item, page_id)
            self._items[page_id] = item
            self._populate(item, page_id, by_parent)
            if by_parent.get(page_id):
                self.tree.Expand(item)

    def add_page(self, parent_id):
        dlg = wx.TextEntryDialog(self, "Sayfa adı:", "Yeni Sayfa")
        try:
            if dlg.ShowModal() != wx.ID_OK:
                return
            title = dlg.GetValue().strip()
        finally:
            dlg.Destroy()

        try:
            page_id = self.store.add_page(parent_id, title)
        except StoreError as err:
            wx.MessageBox(f"Sayfa eklenemedi: {err}", "Veritabanı Hatası", wx.OK | wx.ICON_ERROR, self)
            return

        self.search_box.ChangeValue("")
        self._show_tree()
        self.refresh(select_id=page_id)

    def rename_selected(self):
        page_id = self.selected_page_id()
        if page_id is None:
            return

        current = next(
            (t for pid, _, t, _ in self.store.pages() if pid == page_id),
            "",
        )
        dlg = wx.TextEntryDialog(self, "Yeni sayfa adı:", "Adlandır", value=current)
        try:
            if dlg.ShowModal() != wx.ID_OK:
                return
            title = dlg.GetValue().strip()
        finally:
            dlg.Destroy()

        try:
            self.store.rename_page(page_id, title)
        except StoreError as err:
            wx.MessageBox(f"Sayfa adı değiştirilemedi: {err}", "Veritabanı Hatası", wx.OK | wx.ICON_ERROR, self)
            return

        self.refresh(select_id=self._open_page_id, notify=False)
        if self.on_title_change:
            self.on_title_change(page_id, title)
        if self.search_box.GetValue().strip():
            self._run_search()

    def delete_selected(self):
        page_id = self.selected_page_id()
        if page_id is None:
            return

        answer = wx.MessageBox(
            "Bu sayfa ve varsa alt sayfaları çöp kutusuna taşınsın mı?",
            "Çöp Kutusuna Taşı",
            wx.YES_NO | wx.NO_DEFAULT | wx.ICON_WARNING,
            self,
        )
        if answer != wx.YES:
            return

        self._open(None)
        try:
            self.store.trash_page(page_id)
        except StoreError as err:
            wx.MessageBox(f"Sayfa silinemedi: {err}", "Veritabanı Hatası", wx.OK | wx.ICON_ERROR, self)
            return

        self.search_box.ChangeValue("")
        self._show_tree()
        self.refresh()

    def open_trash(self):
        dlg = TrashDialog(self, self.store)
        try:
            dlg.ShowModal()
            changed = dlg.changed
        finally:
            dlg.Destroy()

        if changed:
            self.search_box.ChangeValue("")
            self._show_tree()
            self.refresh(select_id=self._open_page_id)

    def _on_search_cancel(self, event):
        self.search_box.ChangeValue("")
        self._show_tree()

    def _on_search(self, event):
        self._run_search()

    def _run_search(self):
        query = self.search_box.GetValue().strip()
        if not query:
            self._result_ids = []
            self._show_tree()
            return

        if self.on_before_search:
            self.on_before_search()

        try:
            matches = self.store.search(query)
        except StoreError as err:
            wx.MessageBox(f"Arama yapılamadı: {err}", "Veritabanı Hatası", wx.OK | wx.ICON_ERROR, self)
            return

        self._result_ids = [pid for pid, _ in matches]
        self.results.Set([_label(title) for _, title in matches])
        self._show_results()

    def _on_result_select(self, event):
        idx = self.results.GetSelection()
        if idx != wx.NOT_FOUND and idx < len(self._result_ids):
            page_id = self._result_ids[idx]
            self.select_page(page_id)
            self._open(page_id)

    def _on_begin_drag(self, event):
        item = event.GetItem()
        if not item.IsOk() or item == self.root:
            return
        self._drag_page_id = self.tree.GetItemData(item)
        event.Allow()

    def _on_end_drag(self, event):
        source_id = self._drag_page_id
        self._drag_page_id = None
        if source_id is None:
            return

        target_item = event.GetItem()
        if target_item.IsOk() and target_item != self.root:
            target_id = self.tree.GetItemData(target_item)
        else:
            target_id = None

        if target_id == source_id:
            return

        try:
            self.store.move_page(source_id, target_id)
        except ValueError as err:
            wx.MessageBox(str(err), "Taşıma Hatası", wx.OK | wx.ICON_WARNING, self)
            return
        except StoreError as err:
            wx.MessageBox(f"Sayfa taşınamadı: {err}", "Veritabanı Hatası", wx.OK | wx.ICON_ERROR, self)
            return

        self.refresh(select_id=self._open_page_id, notify=False)

    def _on_select(self, event):
        if self._loading:
            return
        item = event.GetItem()
        if not item.IsOk() or item == self.root:
            return
        page_id = self.tree.GetItemData(item)
        if page_id == self._open_page_id:
            return
        self._open(page_id)

    def _on_context_menu(self, event):
        item = event.GetItem()
        if not item.IsOk() or item == self.root:
            return
        self.tree.SelectItem(item)
        page_id = self.tree.GetItemData(item)

        menu = wx.Menu()
        m_sub = menu.Append(wx.ID_ANY, "Alt sayfa ekle")
        m_ren = menu.Append(wx.ID_ANY, "Adlandır")
        m_del = menu.Append(wx.ID_ANY, "Sil")
        self.Bind(wx.EVT_MENU, lambda e: self.add_page(page_id), m_sub)
        self.Bind(wx.EVT_MENU, lambda e: self.rename_selected(), m_ren)
        self.Bind(wx.EVT_MENU, lambda e: self.delete_selected(), m_del)
        self.PopupMenu(menu)
        menu.Destroy()
