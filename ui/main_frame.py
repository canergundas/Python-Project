import wx

from core.document import Block, Document
from core.store import StoreError
from ui.board import Board
from ui.sidebar import Sidebar


class SimpleEditor(wx.Panel):
    """A'nın gerçek Editor'ı hazır olana kadar geçici metin editörü."""

    def __init__(self, parent, on_change):
        super().__init__(parent)
        self.on_change = on_change
        self.document = None

        self.text = wx.TextCtrl(self, style=wx.TE_MULTILINE)
        self.text.Bind(wx.EVT_TEXT, self._on_text)

        sizer = wx.BoxSizer(wx.VERTICAL)
        sizer.Add(self.text, 1, wx.EXPAND | wx.ALL, 8)
        self.SetSizer(sizer)

    def show(self, document):
        self.document = document
        self.text.ChangeValue("\n".join(b.text for b in document.blocks))

    def _on_text(self, event):
        if self.document is None:
            return
        lines = self.text.GetValue().split("\n")
        self.document.blocks = [Block(text=line) for line in lines]
        self.on_change()

    def undo(self):
        if self.text.CanUndo():
            self.text.Undo()

    def redo(self):
        if self.text.CanRedo():
            self.text.Redo()


try:
    from ui.editor import Editor
except ImportError:
    Editor = SimpleEditor


class MainFrame(wx.Frame):
    AUTOSAVE_MS = 800
    RETRY_MS = 2000

    def __init__(self, store):
        super().__init__(None, title="Notion Klon", size=(960, 640))
        self.SetMinSize((640, 420))
        self.CreateStatusBar()

        self.store = store
        self.current_page_id = None
        self.document = None
        self.dirty = False
        self._save_error_shown = False
        self._board_mode = False
        self._board_parent_id = None

        self.timer = wx.Timer(self)
        self.Bind(wx.EVT_TIMER, self._on_autosave, self.timer)
        self.Bind(wx.EVT_CLOSE, self._on_close)

        splitter = wx.SplitterWindow(self, style=wx.SP_LIVE_UPDATE)
        self.sidebar = Sidebar(splitter, self.store, self.open_page)
        self.sidebar.on_before_search = self.save_now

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

        self.editor = Editor(self.right_panel, self.on_editor_change)
        self.board = Board(
            self.right_panel,
            self.store,
            self._open_card_from_board,
            self._on_board_pages_changed,
        )
        self.board.Hide()

        right_sizer = wx.BoxSizer(wx.VERTICAL)
        right_sizer.Add(toolbar, 0, wx.EXPAND | wx.TOP | wx.BOTTOM, 6)
        right_sizer.Add(wx.StaticLine(self.right_panel), 0, wx.EXPAND)
        right_sizer.Add(self.editor, 1, wx.EXPAND)
        right_sizer.Add(self.board, 1, wx.EXPAND)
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
        m_trash = file_menu.Append(wx.ID_ANY, "Çöp Kutusu")
        file_menu.AppendSeparator()
        m_exit = file_menu.Append(wx.ID_EXIT, "Çıkış\tCtrl+Q")

        edit_menu = wx.Menu()
        m_undo = edit_menu.Append(wx.ID_UNDO, "Geri Al\tCtrl+Z")
        m_redo = edit_menu.Append(wx.ID_REDO, "Yinele\tCtrl+Shift+Z")
        edit_menu.AppendSeparator()
        m_find = edit_menu.Append(wx.ID_FIND, "Ara\tCtrl+F")

        bar.Append(file_menu, "Dosya")
        bar.Append(edit_menu, "Düzenle")
        self.SetMenuBar(bar)

        self.Bind(wx.EVT_MENU, lambda e: self.sidebar.add_page(None), m_new)
        self.Bind(
            wx.EVT_MENU,
            lambda e: self.sidebar.add_page(self.sidebar.selected_page_id()),
            m_sub,
        )
        self.Bind(wx.EVT_MENU, lambda e: self.sidebar.open_trash(), m_trash)
        self.Bind(wx.EVT_MENU, lambda e: self.Close(), m_exit)
        self.Bind(wx.EVT_MENU, lambda e: self.editor.undo(), m_undo)
        self.Bind(wx.EVT_MENU, lambda e: self.editor.redo(), m_redo)
        self.Bind(wx.EVT_MENU, lambda e: self.sidebar.focus_search(), m_find)

    def _set_view(self, board_mode):
        self._board_mode = board_mode
        if board_mode:
            self.editor.Hide()
            self.board.show_page(self.current_page_id)
            self.board.Show()
            self.btn_board.SetLabel("Editöre Dön")
            self.btn_back_board.Hide()
        else:
            self.board.Hide()
            self.editor.Show()
            self.btn_board.SetLabel("Pano")
            self.btn_back_board.Show(self._board_parent_id is not None)
        self.right_panel.Layout()

    def _on_toggle_board(self, event):
        if self.current_page_id is None:
            return
        if not self._board_mode:
            if not self.save_now():
                return
            self._board_parent_id = None
            self._set_view(True)
        else:
            self._set_view(False)

    def _open_card_from_board(self, card_id):
        self._board_parent_id = self.current_page_id
        self.sidebar.select_page(card_id)
        self.open_page(card_id, keep_board_back=True)

    def _on_back_to_board(self, event):
        parent_id = self._board_parent_id
        if parent_id is None:
            return
        if not self.save_now():
            return
        self._board_parent_id = None
        self.sidebar.select_page(parent_id)
        self.open_page(parent_id)
        self._set_view(True)

    def _on_board_pages_changed(self, parent_id):
        self.sidebar.refresh(select_id=parent_id, notify=False)

    def _title_for(self, page_id):
        if page_id is None:
            return ""
        for pid, _, title, _ in self.store.pages():
            if pid == page_id:
                return title.strip() or "Adsız"
        return ""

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
        if not self.dirty or self.current_page_id is None or self.document is None:
            return True
        try:
            self.document.end_typing()
            self.store.save_blocks(self.current_page_id, self.document.blocks)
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
        if not self.save_now():
            return
        if not keep_board_back:
            self._board_parent_id = None
        self.current_page_id = page_id
        self.page_title.SetLabel(self._title_for(page_id))
        if page_id is None:
            self.document = None
            self.editor.show(Document())
            self.editor.Enable(False)
            self.btn_board.Enable(False)
            self._set_view(False)
            return
        try:
            blocks = self.store.load_blocks(page_id)
        except StoreError as err:
            wx.MessageBox(f"Sayfa okunamadı: {err}", "Veritabanı Hatası", wx.OK | wx.ICON_ERROR, self)
            return
        self.document = Document(blocks)
        self.editor.Enable(True)
        self.btn_board.Enable(True)
        self.editor.show(self.document)
        self._set_view(False)
        self.SetStatusText("")

    def _on_close(self, event):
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
