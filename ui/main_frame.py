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
from ui.theme import DARK, LIGHT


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
        self.document = None
        self.dirty = False
        self._save_error_shown = False
        self._board_mode = False
        self._db_mode = False
        self._board_parent_id = None
        self._theme = LIGHT

        self.timer = wx.Timer(self)
        self.Bind(wx.EVT_TIMER, self._on_autosave, self.timer)
        self.Bind(wx.EVT_CLOSE, self._on_close)

        splitter = wx.SplitterWindow(self, style=wx.SP_LIVE_UPDATE)
        self.sidebar = Sidebar(splitter, self.store, self.open_page)
        self.sidebar.on_before_search = self.save_now
        self.sidebar.on_title_change = self._on_title_change

        self.right_panel = wx.Panel(splitter)
        self.page_title = wx.StaticText(self.right_panel, label="")
        font = self.page_title.GetFont()
        font.MakeBold()
        self.page_title.SetFont(font)

        self.btn_back_board = wx.Button(self.right_panel, label="← Panoya Dön")
        self.btn_back_board.Hide()
        self.btn_back_board.Bind(wx.EVT_BUTTON, self._on_back_to_board)

        self.btn_board = wx.Button(self.right_panel, label="Pano")
        self.btn_board.Bind(wx.EVT_BUTTON, self._on_toggle_board)

        toolbar = wx.BoxSizer(wx.HORIZONTAL)
        toolbar.Add(self.page_title, 1, wx.ALIGN_CENTER_VERTICAL | wx.LEFT, 8)
        toolbar.Add(self.btn_back_board, 0, wx.RIGHT, 6)
        toolbar.Add(self.btn_board, 0, wx.RIGHT, 8)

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

        if not self.store.pages():
            self.store.add_page(None, "İlk Sayfa")

        self.sidebar.refresh()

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

        page_menu = wx.Menu()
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
        self.Bind(wx.EVT_MENU, self._on_history, self.m_history)
        self.Bind(wx.EVT_MENU, self._on_convert_to_db, self.m_to_db)
        self.Bind(wx.EVT_MENU, self._on_convert_to_page, self.m_to_page)
        self.Bind(wx.EVT_MENU, self._on_toggle_theme, self.m_dark)

    # --- Sayfa bağlantıları için Editor arayüzü (İş 6) ---

    def page_titles(self):
        return {pid: (title.strip() or "Adsız") for pid, _, title, _ in self.store.pages()}

    def create_page(self, title):
        page_id = self.store.add_page(self.current_page_id, title.strip())
        self.sidebar.refresh(select_id=self.current_page_id, notify=False)
        return page_id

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
                label=title.strip() or "Adsız",
                style=wx.BU_EXACTFIT,
            )
            btn.Bind(wx.EVT_BUTTON, lambda e, target=pid: self.open_page(target))
            row.Add(btn, 0, wx.RIGHT | wx.BOTTOM, 4)
        self.backlinks_sizer.Add(row, 0, wx.EXPAND | wx.ALL, 8)
        self.backlinks_panel.Show()

    # --- Menü işlemleri ---

    def _on_export_markdown(self, event):
        if self.current_page_id is None or self._db_mode or self.document is None:
            wx.MessageBox("Dışa aktarılacak açık bir not sayfası yok.", "Markdown Dışa Aktar", wx.OK | wx.ICON_INFORMATION, self)
            return
        if not self.save_now():
            return
        title = self._title_for(self.current_page_id)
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
        if not self.save_now():
            return
        try:
            self.database_view.data.save(self.current_page_id, Database.new())
        except StoreError as err:
            wx.MessageBox(f"Veritabanına çevrilemedi: {err}", "Veritabanı Hatası", wx.OK | wx.ICON_ERROR, self)
            return
        self.open_page(self.current_page_id)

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
        self.open_page(self.current_page_id)

    def _on_database_change(self):
        self.sidebar.refresh(select_id=self.current_page_id, notify=False)

    # --- Geri al / yinele ve görünüm yönetimi ---

    def _focus_in_search(self):
        focus = wx.Window.FindFocus()
        if focus is None:
            return False
        return focus is self.sidebar.search_box or focus.GetParent() is self.sidebar.search_box

    def _on_undo(self, event):
        if self._focus_in_search():
            focus = wx.Window.FindFocus()
            if hasattr(focus, "CanUndo") and focus.CanUndo():
                focus.Undo()
            return
        if self._board_mode or self._db_mode or self.current_page_id is None:
            return
        self.editor.undo()

    def _on_redo(self, event):
        if self._focus_in_search():
            focus = wx.Window.FindFocus()
            if hasattr(focus, "CanRedo") and focus.CanRedo():
                focus.Redo()
            return
        if self._board_mode or self._db_mode or self.current_page_id is None:
            return
        self.editor.redo()

    def _on_title_change(self, page_id, title):
        if page_id == self.current_page_id:
            self.page_title.SetLabel(title.strip() or "Adsız")

    def _update_page_menu(self):
        has_page = self.current_page_id is not None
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

        self._refresh_backlinks()
        self._update_page_menu()
        self.right_panel.Layout()

    def _on_toggle_board(self, event):
        if self.current_page_id is None or self._db_mode:
            return
        if not self._board_mode:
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
        if not self.save_now():
            return
        self._board_parent_id = None
        self.open_page(parent_id)
        if not self._db_mode:
            self._set_view("board")

    def _on_board_pages_changed(self, parent_id):
        self.sidebar.refresh(select_id=parent_id, notify=False)

    def _title_for(self, page_id):
        if page_id is None:
            return ""
        for pid, _, title, _ in self.store.pages():
            if pid == page_id:
                return title.strip() or "Adsız"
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

    def open_page(self, page_id, keep_board_back=False):
        self.database_view.commit()
        if not self.save_now():
            if self.current_page_id is not None:
                self.sidebar.select_page(self.current_page_id)
            return
        if page_id is None:
            if not keep_board_back:
                self._board_parent_id = None
            self.current_page_id = None
            self.page_title.SetLabel("")
            self.document = None
            self.editor.show(Document())
            self.editor.Enable(False)
            self.btn_board.Enable(False)
            self._set_view("editor")
            return
        try:
            db_obj = self.database_view.data.load(page_id)
            title = self._title_for(page_id)
            blocks = None if db_obj is not None else self.store.load_blocks(page_id)
        except StoreError as err:
            wx.MessageBox(f"Sayfa okunamadı: {err}", "Veritabanı Hatası", wx.OK | wx.ICON_ERROR, self)
            if self.current_page_id is not None:
                self.sidebar.select_page(self.current_page_id)
            return

        if not keep_board_back:
            self._board_parent_id = None
        self.current_page_id = page_id
        self.sidebar.select_page(page_id)
        self.page_title.SetLabel(title)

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
        self.SetStatusText("")

    def _on_close(self, event):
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
        self.timer.Stop()
        self.store.close()
        event.Skip()
