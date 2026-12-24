import wx


def _label(title):
    return title.strip() or "Adsız"


class Sidebar(wx.Panel):
    def __init__(self, parent, store, on_open):
        super().__init__(parent)
        self.store = store
        self.on_open = on_open
        self._items = {}
        self._loading = False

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

        sizer = wx.BoxSizer(wx.VERTICAL)
        sizer.Add(buttons, 0, wx.EXPAND | wx.ALL, 6)
        sizer.Add(self.tree, 1, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 6)
        self.SetSizer(sizer)

    def selected_page_id(self):
        item = self.tree.GetSelection()
        if not item.IsOk() or item == self.root:
            return None
        return self.tree.GetItemData(item)

    def refresh(self, select_id=None):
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
            elif self._items:
                target_id = next(iter(self._items))
            else:
                target_id = None

            if target_id is not None:
                self.tree.SelectItem(self._items[target_id])
        finally:
            self._loading = False

        self.on_open(target_id)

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

        page_id = self.store.add_page(parent_id, title)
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

        self.store.rename_page(page_id, title)
        self.refresh(select_id=page_id)

    def delete_selected(self):
        page_id = self.selected_page_id()
        if page_id is None:
            return

        answer = wx.MessageBox(
            "Bu sayfa ve varsa alt sayfaları silinsin mi?",
            "Sayfayı Sil",
            wx.YES_NO | wx.NO_DEFAULT | wx.ICON_WARNING,
            self,
        )
        if answer != wx.YES:
            return

        self.on_open(None)
        self.store.delete_page(page_id)
        self.refresh()

    def _on_select(self, event):
        if self._loading:
            return
        item = event.GetItem()
        if not item.IsOk() or item == self.root:
            return
        self.on_open(self.tree.GetItemData(item))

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
