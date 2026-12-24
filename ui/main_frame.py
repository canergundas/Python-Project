import wx

from core.document import Block, Document
from core.store import StoreError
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

        self.timer = wx.Timer(self)
        self.Bind(wx.EVT_TIMER, self._on_autosave, self.timer)
        self.Bind(wx.EVT_CLOSE, self._on_close)

        splitter = wx.SplitterWindow(self, style=wx.SP_LIVE_UPDATE)
        self.sidebar = Sidebar(splitter, self.store, self.open_page)
        self.sidebar.on_before_search = self.save_now
        self.editor = Editor(splitter, self.on_editor_change)
        splitter.SplitVertically(self.sidebar, self.editor, 240)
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
        self.Bind(wx.EVT_MENU, lambda e: self.Close(), m_exit)
        self.Bind(wx.EVT_MENU, lambda e: self.editor.undo(), m_undo)
        self.Bind(wx.EVT_MENU, lambda e: self.editor.redo(), m_redo)
        self.Bind(wx.EVT_MENU, lambda e: self.sidebar.focus_search(), m_find)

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

    def open_page(self, page_id):
        if not self.save_now():
            return
        self.current_page_id = page_id
        if page_id is None:
            self.document = None
            self.editor.show(Document())
            self.editor.Enable(False)
            return
        try:
            blocks = self.store.load_blocks(page_id)
        except StoreError as err:
            wx.MessageBox(f"Sayfa okunamadı: {err}", "Veritabanı Hatası", wx.OK | wx.ICON_ERROR, self)
            return
        self.document = Document(blocks)
        self.editor.Enable(True)
        self.editor.show(self.document)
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
