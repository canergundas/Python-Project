import wx

from core.document import Block, Document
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

    def __init__(self, store):
        super().__init__(None, title="Notion Klon", size=(960, 640))
        self.SetMinSize((640, 420))

        self.store = store
        self.current_page_id = None
        self.document = None
        self.dirty = False

        self.timer = wx.Timer(self)
        self.Bind(wx.EVT_TIMER, self._on_autosave, self.timer)
        self.Bind(wx.EVT_CLOSE, self._on_close)

        splitter = wx.SplitterWindow(self, style=wx.SP_LIVE_UPDATE)
        self.sidebar = Sidebar(splitter, self.store, self.open_page)
        self.editor = Editor(splitter, self.on_editor_change)
        splitter.SplitVertically(self.sidebar, self.editor, 240)
        splitter.SetMinimumPaneSize(180)

        if not self.store.pages():
            self.store.add_page(None, "İlk Sayfa")

        self.sidebar.refresh()

    def on_editor_change(self):
        if self.current_page_id is None:
            return
        self.dirty = True
        self.timer.StartOnce(self.AUTOSAVE_MS)

    def _on_autosave(self, event):
        self.save_now()

    def save_now(self):
        self.timer.Stop()
        if not self.dirty or self.current_page_id is None or self.document is None:
            return
        self.document.end_typing()
        self.store.save_blocks(self.current_page_id, self.document.blocks)
        self.dirty = False

    def open_page(self, page_id):
        self.save_now()
        self.current_page_id = page_id
        if page_id is None:
            self.document = None
            self.editor.show(Document())
            self.editor.Enable(False)
            return
        blocks = self.store.load_blocks(page_id)
        self.document = Document(blocks)
        self.editor.Enable(True)
        self.editor.show(self.document)

    def _on_close(self, event):
        self.save_now()
        self.store.close()
        event.Skip()
