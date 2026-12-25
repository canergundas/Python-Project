import json
from pathlib import Path

import wx

from core.database import Database
from core.document import Document
from core.history import History
from core.links import backlinks
from core.markdown import from_markdown, to_markdown
from core.store import StoreError
from ui.board import Board
from ui.database_view import DatabaseView
from ui.editor import Editor
from ui.history_dialog import HistoryDialog
from ui.sidebar import Sidebar
from ui.theme import DARK, LIGHT, QUICK_WIDTH


def _label(title):
    return title.strip() or "Adsız"


class QuickSwitchDialog(wx.Dialog):
    """Ctrl+K ile hızlı sayfa geçiş penceresi."""

    def __init__(self, parent, store):
        super().__init__(parent, title="Hızlı Geçiş", size=(QUICK_WIDTH, 340))
        self.store = store
        self.chosen_id = None
        self._ids = []

        self.query = wx.TextCtrl(self, style=wx.TE_PROCESS_ENTER)
        self.query.SetHint("Sayfa ara...")
        self.listbox = wx.ListBox(self)

        self.query.Bind(wx.EVT_TEXT, lambda e: self._refresh())
        self.query.Bind(wx.EVT_TEXT_ENTER, lambda e: self._choose())
        self.query.Bind(wx.EVT_KEY_DOWN, self._on_key)
        self.listbox.Bind(wx.EVT_LISTBOX_DCLICK, lambda e: self._choose())
        self.listbox.Bind(wx.EVT_KEY_DOWN, self._on_list_key)

        sizer = wx.BoxSizer(wx.VERTICAL)
        sizer.Add(self.query, 0, wx.EXPAND | wx.ALL, 8)
        sizer.Add(self.listbox, 1, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 8)
        self.SetSizer(sizer)

        self._refresh()
        self.query.SetFocus()

    def _refresh(self):
        text = self.query.GetValue().strip()
        try:
            if text:
                rows = self.store.search(text)
            else:
                rows = [(pid, title) for pid, _, title, _ in self.store.pages()]
        except StoreError:
            rows = []

        self._ids = [pid for pid, _ in rows]
        self.listbox.Set([_label(title) for _, title in rows])
        if self._ids:
            self.listbox.SetSelection(0)

    def _move(self, step):
        if not self._ids:
            return
        idx = self.listbox.GetSelection()
        if idx == wx.NOT_FOUND:
            idx = 0
        else:
            idx = max(0, min(len(self._ids) - 1, idx + step))
        self.listbox.SetSelection(idx)

    def _on_key(self, event):
        code = event.GetKeyCode()
        if code == wx.WXK_ESCAPE:
            self.EndModal(wx.ID_CANCEL)
        elif code == wx.WXK_DOWN:
            self._move(1)
        elif code == wx.WXK_UP:
            self._move(-1)
        else:
            event.Skip()

    def _on_list_key(self, event):
        code = event.GetKeyCode()
        if code == wx.WXK_ESCAPE:
            self.EndModal(wx.ID_CANCEL)
        elif code in (wx.WXK_RETURN, wx.WXK_NUMPAD_ENTER):
            self._choose()
        else:
            event.Skip()

    def _choose(self):
        idx = self.listbox.GetSelection()
        if idx != wx.NOT_FOUND and idx < len(self._ids):
            self.chosen_id = self._ids[idx]
            self.EndModal(wx.ID_OK)


class MainFrame(wx.Frame):
    AUTOSAVE_MS = 800
    RETRY_MS = 2000

    def __init__(self, store):
        super().__init__(None, title="Notion Klon", size=(960, 640))
        self.SetMinSize((640, 420))
        self.CreateStatusBar()

        self.store = store
        self.history = History(self.store.db)
        self.current_page_id = None
        self._current_raw_title = ""
        self.document = None
        self.dirty = False
        self._save_error_shown = False
        self._board_mode = False
        self._db_mode = False
        self._board_parent_id = None
        self._theme = LIGHT
        self._nav_back = []
        self._nav_forward = []

        self.timer = wx.Timer(self)
        self.Bind(wx.EVT_TIMER, self._on_autosave, self.timer)
        self.Bind(wx.EVT_CLOSE, self._on_close)

        splitter = wx.SplitterWindow(self, style=wx.SP_LIVE_UPDATE)
        self.sidebar = Sidebar(splitter, self.store, self.open_page)
        self.sidebar.on_before_search = self.save_now
        self.sidebar.on_title_change = self._on_title_change
        self.sidebar.on_favorites_change = self._on_favorites_change
        self.sidebar.on_state_change = self._save_state

        self.right_panel = wx.Panel(splitter)

        self.btn_back = wx.Button(self.right_panel, label="←", style=wx.BU_EXACTFIT)
        self.btn_forward = wx.Button(self.right_panel, label="→", style=wx.BU_EXACTFIT)
        self.btn_back.Bind(wx.EVT_BUTTON, self._on_nav_back)
        self.btn_forward.Bind(wx.EVT_BUTTON, self._on_nav_forward)

        self.breadcrumb_panel = wx.Panel(self.right_panel)
        self.breadcrumb_sizer = wx.BoxSizer(wx.HORIZONTAL)
        self.breadcrumb_panel.SetSizer(self.breadcrumb_sizer)

        self.title_input = wx.TextCtrl(
            self.right_panel,
            style=wx.TE_PROCESS_ENTER | wx.BORDER_NONE,
        )
        self.title_input.SetHint("Adsız")
        font = self.title_input.GetFont()
        font.MakeBold()
        self.title_input.SetFont(font)
        self.title_input.Bind(wx.EVT_TEXT_ENTER, self._on_title_enter)
        self.title_input.Bind(wx.EVT_KILL_FOCUS, self._on_title_blur)

        self.btn_favorite = wx.Button(self.right_panel, label="☆", style=wx.BU_EXACTFIT)
        self.btn_favorite.SetToolTip("Favorilere ekle / çıkar")
        self.btn_favorite.Bind(wx.EVT_BUTTON, self._on_toggle_favorite)

        self.btn_back_board = wx.Button(self.right_panel, label="← Panoya Dön")
        self.btn_back_board.Hide()
        self.btn_back_board.Bind(wx.EVT_BUTTON, self._on_back_to_board)

        self.btn_board = wx.Button(self.right_panel, label="Pano")
        self.btn_board.Bind(wx.EVT_BUTTON, self._on_toggle_board)

        toolbar = wx.BoxSizer(wx.HORIZONTAL)
        toolbar.Add(self.btn_back, 0, wx.ALIGN_CENTER_VERTICAL | wx.LEFT, 6)
        toolbar.Add(self.btn_forward, 0, wx.ALIGN_CENTER_VERTICAL | wx.LEFT, 2)
        toolbar.Add(self.breadcrumb_panel, 0, wx.ALIGN_CENTER_VERTICAL | wx.LEFT, 8)
        toolbar.Add(self.title_input, 1, wx.ALIGN_CENTER_VERTICAL | wx.LEFT | wx.RIGHT, 6)
        toolbar.Add(self.btn_favorite, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 6)
        toolbar.Add(self.btn_back_board, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 6)
        toolbar.Add(self.btn_board, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 8)

        self.editor = Editor(self.right_panel, self.on_editor_change, self)
        self.board = Board(
            self.right_panel,
            self.store,
            self._open_card_from_board,
            self._on_board_pages_changed,
        )
        self.board.Hide()

        self.database_view = DatabaseView(
            self.right_panel,
            self.store,
            self.open_page,
            self._on_database_change,
        )
        self.database_view.Hide()

        self.backlinks_panel = wx.Panel(self.right_panel)
        self.backlinks_sizer = wx.BoxSizer(wx.VERTICAL)
        self.backlinks_panel.SetSizer(self.backlinks_sizer)
        self.backlinks_panel.Hide()

        right_sizer = wx.BoxSizer(wx.VERTICAL)
        right_sizer.Add(toolbar, 0, wx.EXPAND | wx.TOP | wx.BOTTOM, 6)
        right_sizer.Add(wx.StaticLine(self.right_panel), 0, wx.EXPAND)
        right_sizer.Add(self.editor, 1, wx.EXPAND)
        right_sizer.Add(self.board, 1, wx.EXPAND)
        right_sizer.Add(self.database_view, 1, wx.EXPAND)
        right_sizer.Add(self.backlinks_panel, 0, wx.EXPAND)
        self.right_panel.SetSizer(right_sizer)

        splitter.SplitVertically(self.sidebar, self.right_panel, 240)
        splitter.SetMinimumPaneSize(180)
        splitter.SetSashGravity(0.0)

        self._build_menu()
        self._update_nav_buttons()

        if not self.store.pages():
            self.store.add_page(None, "İlk Sayfa")

        state = self._load_state()
        self.sidebar.set_collapsed(state.get("collapsed", []))
        self.sidebar.refresh(select_id=state.get("last_page"))

    def _build_menu(self):
        bar = wx.MenuBar()

        file_menu = wx.Menu()
        m_new = file_menu.Append(wx.ID_NEW, "Yeni Sayfa\tCtrl+N")
        m_sub = file_menu.Append(wx.ID_ANY, "Yeni Alt Sayfa\tCtrl+Shift+N")
        file_menu.AppendSeparator()
        m_import = file_menu.Append(wx.ID_ANY, "Markdown İçe Aktar…")
        m_export = file_menu.Append(wx.ID_ANY, "Markdown Olarak Dışa Aktar…")
        file_menu.AppendSeparator()
        m_trash = file_menu.Append(wx.ID_ANY, "Çöp Kutusu")
        file_menu.AppendSeparator()
        m_exit = file_menu.Append(wx.ID_EXIT, "Çıkış\tCtrl+Q")

        edit_menu = wx.Menu()
        m_undo = edit_menu.Append(wx.ID_UNDO, "Geri Al\tCtrl+Z")
        m_redo = edit_menu.Append(wx.ID_REDO, "Yinele\tCtrl+Shift+Z")
        edit_menu.AppendSeparator()
        m_find = edit_menu.Append(wx.ID_FIND, "Ara\tCtrl+F")
        m_quick = edit_menu.Append(wx.ID_ANY, "Hızlı Geçiş…\tCtrl+K")

        page_menu = wx.Menu()
        self.m_back = page_menu.Append(wx.ID_ANY, "Geri\tAlt+Left")
        self.m_forward = page_menu.Append(wx.ID_ANY, "İleri\tAlt+Right")
        page_menu.AppendSeparator()
        self.m_duplicate = page_menu.Append(wx.ID_ANY, "Sayfayı Çoğalt")
        self.m_history = page_menu.Append(wx.ID_ANY, "Sürüm Geçmişi…")
        page_menu.AppendSeparator()
        self.m_to_db = page_menu.Append(wx.ID_ANY, "Veritabanına Çevir")
        self.m_to_page = page_menu.Append(wx.ID_ANY, "Normal Sayfaya Çevir")

        view_menu = wx.Menu()
        self.m_dark = view_menu.AppendCheckItem(wx.ID_ANY, "Koyu Tema")

        bar.Append(file_menu, "Dosya")
        bar.Append(edit_menu, "Düzenle")
        bar.Append(page_menu, "Sayfa")
        bar.Append(view_menu, "Görünüm")
        self.SetMenuBar(bar)

        self.Bind(wx.EVT_MENU, lambda e: self.sidebar.add_page(None), m_new)
        self.Bind(
            wx.EVT_MENU,
            lambda e: self.sidebar.add_page(self.sidebar.selected_page_id()),
            m_sub,
        )
        self.Bind(wx.EVT_MENU, self._on_import_markdown, m_import)
        self.Bind(wx.EVT_MENU, self._on_export_markdown, m_export)
        self.Bind(wx.EVT_MENU, lambda e: self.sidebar.open_trash(), m_trash)
        self.Bind(wx.EVT_MENU, lambda e: self.Close(), m_exit)
        self.Bind(wx.EVT_MENU, self._on_undo, m_undo)
        self.Bind(wx.EVT_MENU, self._on_redo, m_redo)
        self.Bind(wx.EVT_MENU, lambda e: self.sidebar.focus_search(), m_find)
        self.Bind(wx.EVT_MENU, self._on_quick_switch, m_quick)
        self.Bind(wx.EVT_MENU, self._on_nav_back, self.m_back)
        self.Bind(wx.EVT_MENU, self._on_nav_forward, self.m_forward)
        self.Bind(wx.EVT_MENU, lambda e: self.sidebar.duplicate_page(self.current_page_id), self.m_duplicate)
        self.Bind(wx.EVT_MENU, self._on_history, self.m_history)
        self.Bind(wx.EVT_MENU, self._on_convert_to_db, self.m_to_db)
        self.Bind(wx.EVT_MENU, self._on_convert_to_page, self.m_to_page)
        self.Bind(wx.EVT_MENU, self._on_toggle_theme, self.m_dark)

    # --- Durum hatırlama (son açılan sayfa ve kapalı dallar) ---

    def _state_path(self):
        path = getattr(self.store, "path", None)
        if not path or path == ":memory:":
            return None
        return Path(path).with_suffix(".state.json")

    def _load_state(self):
        path = self._state_path()
        if path is None or not path.exists():
            return {}
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            return data if isinstance(data, dict) else {}
        except (OSError, ValueError):
            return {}

    def _save_state(self):
        path = self._state_path()
        if path is None:
            return
        data = {
            "last_page": self.current_page_id,
            "collapsed": self.sidebar.get_collapsed(),
        }
        try:
            path.write_text(json.dumps(data), encoding="utf-8")
        except OSError:
            pass

    # --- Sayfa bağlantıları için Editor arayüzü (İş 6) ---

    def page_titles(self):
        return {pid: _label(title) for pid, _, title, _ in self.store.pages()}

    def create_page(self, title):
        page_id = self.store.add_page(self.current_page_id, title.strip())
        self.sidebar.refresh(select_id=self.current_page_id, notify=False)
        return page_id

    def _refresh_breadcrumb(self):
        self.breadcrumb_panel.DestroyChildren()
        if self.current_page_id is None:
            self.breadcrumb_panel.Hide()
            return
        try:
            path = self.store.page_path(self.current_page_id)
        except StoreError:
            path = []
        ancestors = path[:-1]
        if not ancestors:
            self.breadcrumb_panel.Hide()
            return

        for pid, title in ancestors:
            btn = wx.Button(
                self.breadcrumb_panel,
                label=_label(title),
                style=wx.BU_EXACTFIT | wx.BORDER_NONE,
            )
            btn.SetCursor(wx.Cursor(wx.CURSOR_HAND))
            btn.Bind(wx.EVT_BUTTON, lambda e, target=pid: self.open_page(target))
            self.breadcrumb_sizer.Add(btn, 0, wx.ALIGN_CENTER_VERTICAL)
            sep = wx.StaticText(self.breadcrumb_panel, label=" / ")
            self.breadcrumb_sizer.Add(sep, 0, wx.ALIGN_CENTER_VERTICAL)

        self.breadcrumb_panel.Show()
        self.breadcrumb_panel.Layout()

    def _refresh_backlinks(self):
        self.backlinks_panel.DestroyChildren()
        if self.current_page_id is None or self._board_mode or self._db_mode:
            self.backlinks_panel.Hide()
            return
        try:
            links = backlinks(self.store.db, self.current_page_id)
        except StoreError:
            links = []
        if not links:
            self.backlinks_panel.Hide()
            return

        self.backlinks_sizer.Add(wx.StaticLine(self.backlinks_panel), 0, wx.EXPAND)
        row = wx.WrapSizer(wx.HORIZONTAL)
        lbl = wx.StaticText(self.backlinks_panel, label="Bu sayfaya bağlantı verenler:")
        row.Add(lbl, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 8)
        for pid, title in links:
            btn = wx.Button(
                self.backlinks_panel,
                label=_label(title),
                style=wx.BU_EXACTFIT,
            )
            btn.Bind(wx.EVT_BUTTON, lambda e, target=pid: self.open_page(target))
            row.Add(btn, 0, wx.RIGHT | wx.BOTTOM, 4)
        self.backlinks_sizer.Add(row, 0, wx.EXPAND | wx.ALL, 8)
        self.backlinks_panel.Show()

    # --- Geri / ileri gezinti ---

    def _active_ids(self):
        return {pid for pid, _, _, _ in self.store.pages()}

    def _update_nav_buttons(self):
        has_back = bool(self._nav_back)
        has_fwd = bool(self._nav_forward)
        self.btn_back.Enable(has_back)
        self.btn_forward.Enable(has_fwd)
        if hasattr(self, "m_back"):
            self.m_back.Enable(has_back)
            self.m_forward.Enable(has_fwd)

    def _on_nav_back(self, event):
        active = self._active_ids()
        while self._nav_back:
            target = self._nav_back.pop()
            if target in active and target != self.current_page_id:
                if self.current_page_id is not None:
                    self._nav_forward.append(self.current_page_id)
                self.open_page(target, record_history=False)
                self._update_nav_buttons()
                return
        self._update_nav_buttons()

    def _on_nav_forward(self, event):
        active = self._active_ids()
        while self._nav_forward:
            target = self._nav_forward.pop()
            if target in active and target != self.current_page_id:
                if self.current_page_id is not None:
                    self._nav_back.append(self.current_page_id)
                self.open_page(target, record_history=False)
                self._update_nav_buttons()
                return
        self._update_nav_buttons()

    # --- Başlık düzenleme, favori ve Ctrl+K ---

    def _commit_title(self):
        if self.current_page_id is None:
            return
        new_title = self.title_input.GetValue().strip()
        if new_title == self._current_raw_title:
            return
        try:
            self.store.rename_page(self.current_page_id, new_title)
        except StoreError as err:
            wx.MessageBox(f"Sayfa adı değiştirilemedi: {err}", "Veritabanı Hatası", wx.OK | wx.ICON_ERROR, self)
            self.title_input.ChangeValue(self._current_raw_title)
            return
        self._current_raw_title = new_title
        self.sidebar.refresh(select_id=self.current_page_id, notify=False)

    def _on_title_enter(self, event):
        self._commit_title()
        if not self._board_mode and not self._db_mode:
            self.editor.SetFocus()

    def _on_title_blur(self, event):
        self._commit_title()
        event.Skip()

    def _update_favorite_button(self):
        if self.current_page_id is None:
            self.btn_favorite.SetLabel("☆")
            self.btn_favorite.Enable(False)
            return
        self.btn_favorite.Enable(True)
        fav = self.store.is_favorite(self.current_page_id)
        self.btn_favorite.SetLabel("★" if fav else "☆")

    def _on_toggle_favorite(self, event):
        if self.current_page_id is None:
            return
        self.sidebar.toggle_favorite(self.current_page_id)

    def _on_favorites_change(self, page_id):
        if page_id == self.current_page_id:
            self._update_favorite_button()

    def _on_quick_switch(self, event):
        self._commit_title()
        if not self.save_now():
            return
        with QuickSwitchDialog(self, self.store) as dlg:
            if dlg.ShowModal() == wx.ID_OK and dlg.chosen_id is not None:
                self.open_page(dlg.chosen_id)

    # --- Menü işlemleri ---

    def _on_export_markdown(self, event):
        if self.current_page_id is None or self._db_mode or self.document is None:
            wx.MessageBox("Dışa aktarılacak açık bir not sayfası yok.", "Markdown Dışa Aktar", wx.OK | wx.ICON_INFORMATION, self)
            return
        self._commit_title()
        if not self.save_now():
            return
        title = _label(self._raw_title_for(self.current_page_id))
        md = to_markdown(title, self.document.blocks)
        with wx.FileDialog(
            self,
            "Markdown Olarak Dışa Aktar",
            defaultFile=f"{title}.md",
            wildcard="Markdown (*.md)|*.md",
            style=wx.FD_SAVE | wx.FD_OVERWRITE_PROMPT,
        ) as dlg:
            if dlg.ShowModal() != wx.ID_OK:
                return
            path = Path(dlg.GetPath())
        try:
            path.write_text(md, encoding="utf-8")
        except OSError as err:
            wx.MessageBox(f"Dosya yazılamadı: {err}", "Dışa Aktarma Hatası", wx.OK | wx.ICON_ERROR, self)
            return
        self.SetStatusText(f"Dışa aktarıldı: {path.name}")

    def _on_import_markdown(self, event):
        self._commit_title()
        if not self.save_now():
            return
        with wx.FileDialog(
            self,
            "Markdown İçe Aktar",
            wildcard="Markdown (*.md;*.txt)|*.md;*.txt|Tüm dosyalar (*.*)|*.*",
            style=wx.FD_OPEN | wx.FD_FILE_MUST_EXIST,
        ) as dlg:
            if dlg.ShowModal() != wx.ID_OK:
                return
            path = Path(dlg.GetPath())
        try:
            text = path.read_text(encoding="utf-8")
        except OSError as err:
            wx.MessageBox(f"Dosya okunamadı: {err}", "İçe Aktarma Hatası", wx.OK | wx.ICON_ERROR, self)
            return
        blocks = from_markdown(text)
        try:
            page_id = self.store.add_page(None, path.stem)
            self.store.save_blocks(page_id, blocks)
        except StoreError as err:
            wx.MessageBox(f"Sayfa oluşturulamadı: {err}", "Veritabanı Hatası", wx.OK | wx.ICON_ERROR, self)
            return
        self.sidebar.refresh(select_id=page_id)

    def _on_toggle_theme(self, event):
        self._theme = DARK if self.m_dark.IsChecked() else LIGHT
        self.editor.set_theme(self._theme)
        self.database_view.set_theme(self._theme)

    def _on_history(self, event):
        if self.current_page_id is None or self._db_mode:
            return
        if not self.save_now():
            return
        with HistoryDialog(self, self.history, self.current_page_id) as dialog:
            if dialog.ShowModal() == wx.ID_OK:
                if self._board_mode:
                    self._set_view("editor")
                self.editor.restore(dialog.chosen_blocks())

    def _on_convert_to_db(self, event):
        if self.current_page_id is None or self._db_mode:
            return
        self._commit_title()
        if not self.save_now():
            return
        try:
            self.database_view.data.save(self.current_page_id, Database.new())
        except StoreError as err:
            wx.MessageBox(f"Veritabanına çevrilemedi: {err}", "Veritabanı Hatası", wx.OK | wx.ICON_ERROR, self)
            return
        self.open_page(self.current_page_id, record_history=False)

    def _on_convert_to_page(self, event):
        if self.current_page_id is None or not self._db_mode:
            return
        answer = wx.MessageBox(
            "Bu veritabanı normal sayfaya çevrilsin mi?\n"
            "Satırlar alt sayfa olarak kalır, ancak Durum, Tarih gibi tüm özellik değerleri silinir.",
            "Normal Sayfaya Çevir",
            wx.YES_NO | wx.NO_DEFAULT | wx.ICON_WARNING,
            self,
        )
        if answer != wx.YES:
            return
        self.database_view.commit()
        try:
            self.database_view.data.remove(self.current_page_id)
        except StoreError as err:
            wx.MessageBox(f"Normal sayfaya çevrilemedi: {err}", "Veritabanı Hatası", wx.OK | wx.ICON_ERROR, self)
            return
        self.open_page(self.current_page_id, record_history=False)

    def _on_database_change(self):
        self.sidebar.refresh(select_id=self.current_page_id, notify=False)

    # --- Geri al / yinele ve görünüm yönetimi ---

    def _focus_in_text_input(self):
        focus = wx.Window.FindFocus()
        if focus is None:
            return None
        if (
            focus is self.sidebar.search_box
            or focus.GetParent() is self.sidebar.search_box
            or focus is self.title_input
        ):
            return focus
        return None

    def _on_undo(self, event):
        target = self._focus_in_text_input()
        if target is not None:
            if hasattr(target, "CanUndo") and target.CanUndo():
                target.Undo()
            return
        if self._board_mode or self._db_mode or self.current_page_id is None:
            return
        self.editor.undo()

    def _on_redo(self, event):
        target = self._focus_in_text_input()
        if target is not None:
            if hasattr(target, "CanRedo") and target.CanRedo():
                target.Redo()
            return
        if self._board_mode or self._db_mode or self.current_page_id is None:
            return
        self.editor.redo()

    def _on_title_change(self, page_id, title):
        if page_id == self.current_page_id:
            self._current_raw_title = title.strip()
            self.title_input.ChangeValue(self._current_raw_title)
        self._refresh_breadcrumb()
        self.right_panel.Layout()

    def _update_page_menu(self):
        has_page = self.current_page_id is not None
        self.m_duplicate.Enable(has_page)
        self.m_history.Enable(has_page and not self._db_mode)
        self.m_to_db.Enable(has_page and not self._db_mode)
        self.m_to_page.Enable(has_page and self._db_mode)

    def _set_view(self, mode):
        self._board_mode = mode == "board"
        self._db_mode = mode == "database"

        self.editor.Show(mode == "editor")
        self.board.Show(mode == "board")
        self.database_view.Show(mode == "database")

        if mode == "board":
            self.board.show_page(self.current_page_id)
            self.btn_board.SetLabel("Editöre Dön")
            self.btn_board.Show(True)
            self.btn_back_board.Hide()
        elif mode == "database":
            self.btn_board.Hide()
            self.btn_back_board.Hide()
        else:
            self.btn_board.SetLabel("Pano")
            self.btn_board.Show(True)
            self.btn_back_board.Show(self._board_parent_id is not None)

        self._refresh_breadcrumb()
        self._refresh_backlinks()
        self._update_favorite_button()
        self._update_page_menu()
        self._update_nav_buttons()
        self.right_panel.Layout()

    def _on_toggle_board(self, event):
        if self.current_page_id is None or self._db_mode:
            return
        if not self._board_mode:
            self._commit_title()
            if not self.save_now():
                return
            self._board_parent_id = None
            self._set_view("board")
        else:
            self._set_view("editor")

    def _open_card_from_board(self, card_id):
        self._board_parent_id = self.current_page_id
        self.open_page(card_id, keep_board_back=True)

    def _on_back_to_board(self, event):
        parent_id = self._board_parent_id
        if parent_id is None:
            return
        self._commit_title()
        if not self.save_now():
            return
        self._board_parent_id = None
        self.open_page(parent_id)
        if not self._db_mode:
            self._set_view("board")

    def _on_board_pages_changed(self, parent_id):
        self.sidebar.refresh(select_id=parent_id, notify=False)

    def _raw_title_for(self, page_id):
        if page_id is None:
            return ""
        for pid, _, title, _ in self.store.pages():
            if pid == page_id:
                return title.strip()
        return ""

    # --- Kayıt ve sayfa açma ---

    def on_editor_change(self):
        if self.current_page_id is None:
            return
        self.dirty = True
        self.SetStatusText("Değişiklikler bekleniyor...")
        self.timer.StartOnce(self.AUTOSAVE_MS)

    def _on_autosave(self, event):
        self.save_now()

    def save_now(self):
        self.timer.Stop()
        if self._db_mode:
            self.database_view.commit()
        if not self.dirty or self.current_page_id is None or self.document is None:
            return True
        try:
            self.document.end_typing()
            self.store.save_blocks(self.current_page_id, self.document.blocks)
            self.history.add(self.current_page_id, self.document.blocks)
        except StoreError as err:
            self.SetStatusText("Kayıt hatası — yeniden deneniyor...")
            if not self._save_error_shown:
                self._save_error_shown = True
                wx.MessageBox(
                    f"Not kaydedilemedi ({err}).\n"
                    "Yazınız ekranda korunuyor; kayıt otomatik olarak yeniden denenecek.",
                    "Kayıt Hatası",
                    wx.OK | wx.ICON_ERROR,
                    self,
                )
            self.timer.StartOnce(self.RETRY_MS)
            return False

        self.dirty = False
        self._save_error_shown = False
        self.SetStatusText("Kaydedildi")
        return True

    def open_page(self, page_id, keep_board_back=False, record_history=True):
        self._commit_title()
        self.database_view.commit()
        if not self.save_now():
            if self.current_page_id is not None:
                self.sidebar.select_page(self.current_page_id)
            return
        if page_id is None:
            if not keep_board_back:
                self._board_parent_id = None
            self.current_page_id = None
            self._current_raw_title = ""
            self.title_input.ChangeValue("")
            self.title_input.Enable(False)
            self.document = None
            self.editor.show(Document())
            self.editor.Enable(False)
            self.btn_board.Enable(False)
            self._set_view("editor")
            return
        try:
            db_obj = self.database_view.data.load(page_id)
            raw_title = self._raw_title_for(page_id)
            blocks = None if db_obj is not None else self.store.load_blocks(page_id)
        except StoreError as err:
            wx.MessageBox(f"Sayfa okunamadı: {err}", "Veritabanı Hatası", wx.OK | wx.ICON_ERROR, self)
            if self.current_page_id is not None:
                self.sidebar.select_page(self.current_page_id)
            return

        if record_history and self.current_page_id is not None and self.current_page_id != page_id:
            self._nav_back.append(self.current_page_id)
            self._nav_forward.clear()

        if not keep_board_back:
            self._board_parent_id = None
        self.current_page_id = page_id
        self._current_raw_title = raw_title
        self.sidebar.select_page(page_id)
        self.title_input.Enable(True)
        self.title_input.ChangeValue(raw_title)

        if db_obj is not None:
            self.document = None
            self.btn_board.Enable(False)
            self.database_view.show(page_id)
            self._set_view("database")
        else:
            self.document = Document(blocks)
            self.editor.Enable(True)
            self.btn_board.Enable(True)
            self.editor.show(self.document)
            try:
                self.history.add(page_id, self.document.blocks)
            except StoreError:
                pass
            self._set_view("editor")
        self._save_state()
        self.SetStatusText("")

    def _on_close(self, event):
        self._commit_title()
        self.database_view.commit()
        if not self.save_now() and event.CanVeto():
            answer = wx.MessageBox(
                "Son değişiklikler kaydedilemedi. Yine de çıkmak istiyor musunuz?",
                "Kayıt Hatası",
                wx.YES_NO | wx.NO_DEFAULT | wx.ICON_WARNING,
                self,
            )
            if answer != wx.YES:
                event.Veto()
                return
        self._save_state()
        self.timer.Stop()
        self.store.close()
        event.Skip()
