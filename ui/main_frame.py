import wx

from core.document import Document
from core.history import History
from core.images import Images
from core.links import backlinks
from core.page_look import Look, LookStore
from core.settings import Settings
from core.store import StoreError
from ui.block_row import BlockRow
from ui.database_view import SIDE, DatabaseView
from ui.dialogs import ask, show_error
from ui.editor import Editor
from ui.page_head import PageHead
from ui.page_menu import PageMenu
from ui.quick_find import QuickFind
from ui.sidebar import Sidebar
from ui.simple_table import SimpleTable
from ui.theme import THEME as theme
from ui.theme import GAP, TITLE_SIZE, color_title_bar, use_theme, px
from ui.top_bar import TopBar
from ui.widgets import FlatButton, ui_font


class MainFrame(wx.Frame):
    AUTOSAVE_MS = 800
    RETRY_MS = 2000

    def __init__(self, store):
        super().__init__(None, title="Notion Klon", size=(px(1200), px(800)))
        self.SetMinSize((px(640), px(420)))
        self.settings = Settings(store.db)
        use_theme(self.settings.get("theme", "dark"))
        color_title_bar(self)
        self.SetBackgroundColour(theme["back"])

        self.store = store
        self.history = History(store.db)
        self.looks, self.images = LookStore(store), Images(store.db)
        self.look = Look()         # açık sayfanın simgesi, kapağı ve yazı tipi
        self.current_page_id = None
        self.document = None
        self.title = ""            # açık sayfanın adı; yazılırken Store'dan yenidir
        self.dirty = False
        self._save_error_shown = False
        self.visited = []          # açılan sayfalar, Alt+Sol ve Alt+Sağ için
        self.place = -1            # visited içinde bulunduğumuz yer

        self.timer = wx.Timer(self)
        self.Bind(wx.EVT_TIMER, self._on_autosave, self.timer)
        self.Bind(wx.EVT_CLOSE, self._on_close)

        self.sidebar = Sidebar(self, store, self)
        self.right_panel = wx.Panel(self)
        self.right_panel.SetBackgroundColour(theme["back"])
        self.page_menu = PageMenu(self)
        self.top_bar = TopBar(self.right_panel, self)
        self.editor = Editor(self.right_panel, self.on_editor_change, self)
        self.editor.set_theme(theme)
        self.database_view = DatabaseView(self.right_panel, store, self.open_page, self.pages_changed, self.page_icons, self.images)
        self.database_view.set_theme(theme)
        self.database_title = wx.TextCtrl(self.right_panel, style=wx.BORDER_NONE)
        self.database_title.SetFont(ui_font(TITLE_SIZE, 700))
        self.database_title.SetBackgroundColour(theme["back"])
        self.database_title.SetForegroundColour(theme["text"])
        self.database_title.SetHint("Adsız")
        self.database_title.SetMargins(0)    # tablonun sol kenarıyla hizalı
        self.database_title.Bind(wx.EVT_TEXT, self._on_database_title)
        self.database_head = PageHead(self.right_panel, self, self.database_title, SIDE, SIDE + 10)
        self.empty = self._build_empty()

        right_sizer = wx.BoxSizer(wx.VERTICAL)
        right_sizer.Add(self.top_bar, 0, wx.EXPAND)
        right_sizer.Add(self.database_head, 0, wx.EXPAND)
        right_sizer.Add(self.database_title, 0, wx.EXPAND | wx.LEFT | wx.RIGHT, SIDE)
        for view in (self.editor, self.database_view, self.empty):
            right_sizer.Add(view, 1, wx.EXPAND)
        self.right_panel.SetSizer(right_sizer)
        sizer = wx.BoxSizer(wx.HORIZONTAL)
        sizer.Add(self.sidebar, 0, wx.EXPAND)
        sizer.Add(self.right_panel, 1, wx.EXPAND)
        self.SetSizer(sizer)
        self._build_shortcuts()

        self.sidebar.list.open |= {tuple(key) for key in self.settings.get("open", [])}
        self.sidebar.refresh()
        titles, last = self.page_titles(), self.settings.get("page", None)
        self.open_page(last if last in titles else next(iter(titles), None))

    def _build_empty(self):
        """Hiç sayfa yokken görünen yazı ve düğme."""
        panel = wx.Panel(self.right_panel)
        text = wx.StaticText(panel, label="Henüz sayfa yok")
        text.SetFont(ui_font())
        text.SetForegroundColour(theme["faint"])
        button = FlatButton(panel, "Yeni sayfa", "add")
        button.Bind(wx.EVT_BUTTON, lambda event: self.sidebar.add_page())
        sizer = wx.BoxSizer(wx.VERTICAL)
        sizer.AddStretchSpacer()
        sizer.Add(text, 0, wx.ALIGN_CENTRE)
        sizer.Add(button, 0, wx.ALIGN_CENTRE | wx.TOP, GAP)
        sizer.AddStretchSpacer()
        panel.SetSizer(sizer)
        return panel

    def _build_shortcuts(self):
        """Menü çubuğu olmadığı için kısayollar doğrudan pencereye bağlanır."""
        shift = wx.ACCEL_CTRL | wx.ACCEL_SHIFT
        entries = []
        for flags, key, action in (
            (wx.ACCEL_CTRL, ord("N"), self.sidebar.add_page),
            (shift, ord("N"), lambda: self.sidebar.add_page(self.current_page_id)),
            (wx.ACCEL_CTRL, ord("K"), self.open_search),
            (wx.ACCEL_CTRL, ord("F"), self.open_search),
            (wx.ACCEL_CTRL, ord("Z"), lambda: self.undo("Undo")),
            (shift, ord("Z"), lambda: self.undo("Redo")),
            (wx.ACCEL_CTRL, ord("Y"), lambda: self.undo("Redo")),
            (wx.ACCEL_ALT, wx.WXK_LEFT, lambda: self.go(-1)),
            (wx.ACCEL_ALT, wx.WXK_RIGHT, lambda: self.go(1)),
            (wx.ACCEL_CTRL, ord("\\"), self.toggle_sidebar),
            (shift, ord("L"), self.toggle_theme),
        ):
            id = wx.NewIdRef()
            self.Bind(wx.EVT_MENU, lambda event, action=action: action(), id=id)
            entries.append(wx.AcceleratorEntry(flags, key, id))
        self.SetAcceleratorTable(wx.AcceleratorTable(entries))

    # --- Editörün kullandığı "pages" işlevleri ---

    def page_titles(self):
        return {id: title for id, _, title, _ in self.store.pages()}

    def page_icons(self):
        return self.sidebar.list.icons

    def set_look(self, look):
        """Açık sayfanın simgesini, kapağını ya da yazı tipini değiştirir ve kaydeder."""
        self.look = look
        self.sidebar.change(self.looks.save, self.current_page_id, look)
        self.editor.set_look(look) if self.document else self.database_head.show(look)
        self.right_panel.Layout()

    def create_page(self, title):
        """Açık sayfanın altına sayfa ekler. Hata olursa söyler ve bağlantı eklenmesin diye editöre de iletir."""
        self.save_now()
        try:
            page_id = self.store.add_page(self.current_page_id, title)
        except StoreError as err:
            show_error(self, f"Sayfa eklenemedi: {err}")
            raise
        self.sidebar.refresh()
        return page_id

    def property_row(self):
        """Açık sayfa bir veritabanının satırıysa (veritabanının id'si, ayarları, satır); değilse None."""
        data = self.database_view.data
        parent = next((parent for id, parent, *_ in self.store.pages() if id == self.current_page_id), None)
        database = data.load(parent)
        if not database:
            return None
        return parent, database, next(row for row in data.rows(parent) if row.id == self.current_page_id)

    def commit(self):
        """Yarım yazılmış hücre ya da özellik kaybolmasın."""
        self.database_view.commit()
        self.editor.commit()

    def backlinks(self):
        return backlinks(self.store.db, self.current_page_id)

    def _on_database_title(self, event):
        # Windows yazı rengi değişince de bu olayı gönderir; o zaman ad aynıdır
        if self.database_title.GetValue() != self.title:
            self.set_title(self.database_title.GetValue())

    def set_title(self, title):
        """Sayfa adı yazıldıkça çağrılır; Store'a otomatik kayıtla gider."""
        self.title = title
        self.sidebar.list.set_title(self.current_page_id, title)
        self._show_path()
        self.on_editor_change()

    # --- Kayıt ---

    def on_editor_change(self):
        if self.current_page_id is None:
            return
        self.dirty = True
        self.timer.StartOnce(self.AUTOSAVE_MS)

    def _on_autosave(self, event):
        self.save_now()

    def save_now(self):
        self.timer.Stop()
        if not self.dirty:
            return True
        try:
            if self.document:    # veritabanı sayfasında yalnızca ad değişir
                self.document.end_typing()
                self.store.save_blocks(self.current_page_id, self.document.blocks)
            self.store.rename_page(self.current_page_id, self.title.strip())
        except StoreError as err:
            self.top_bar.set_error("Kaydedilemedi, yeniden deneniyor")
            self.timer.StartOnce(self.RETRY_MS)
            if not self._save_error_shown:
                self._save_error_shown = True
                show_error(self, f"Not kaydedilemedi ({err}).\n"
                                 "Yazınız ekranda korunuyor; kayıt otomatik olarak yeniden denenecek.")
            return False
        self.dirty = False
        self._save_error_shown = False
        self.top_bar.set_error("")
        self._add_version()
        return True

    def _add_version(self):
        if not self.document:
            return
        try:
            self.history.add(self.current_page_id, self.document.blocks)
        except StoreError:
            pass    # sayfanın kendisi kayıtlı; sürüm sonraki kayıtta yeniden denenir

    # --- Sayfa açma ---

    def is_database(self, page_id):
        return self.database_view.data.load(page_id) is not None

    def open_page(self, page_id):
        """Sayfayı açar; açılamazsa eski sayfa ekranda kalır ve False döner."""
        self.commit()
        if not self.save_now():
            return False
        try:
            titles = self.page_titles()
            if page_id is not None and page_id not in titles:
                show_error(self, "Bu sayfa silinmiş.")
                return False
            blocks = self.store.load_blocks(page_id)
            is_database = self.is_database(page_id)
            look = self.looks.load(page_id)
        except StoreError as err:
            show_error(self, f"Sayfa okunamadı: {err}")
            return False
        # Okuma başarılı olmadan buraya gelinmez: yoksa eski yazı yeni sayfanın üstüne kaydedilirdi
        self.current_page_id = page_id
        self.title = titles.get(page_id, "")
        self.look = look
        self.document = None
        if is_database:
            self._show_view(self.database_view)
            self.database_title.ChangeValue(self.title)
            self.database_head.show(look)
            self.right_panel.Layout()
            self.database_view.show(page_id)
        elif page_id is not None:
            self.document = Document(blocks)
            self._show_view(self.editor)
            self.editor.show(self.document, self.title)
            self._add_version()
        else:
            self._show_view(self.empty)
        if page_id is not None and self.visited[self.place:self.place + 1] != [page_id]:
            self.place += 1
            self.visited[self.place:] = [page_id]
        if page_id is not None:    # also when going back or forward
            self.settings.set("page", page_id)
            self.store.mark_opened(page_id)
        self.sidebar.list.show_current(page_id)
        self._show_path()
        return True

    def _show_view(self, shown):
        for view in (self.editor, self.database_view, self.empty):
            view.Show(view == shown)
        self.database_title.Show(shown == self.database_view)
        self.database_head.Show(shown == self.database_view)
        self.right_panel.Layout()

    def _show_path(self):
        pages = self.sidebar.list
        path = [(id, pages.titles[id], pages.icon(id)) for id in pages.path(self.current_page_id)]
        self.top_bar.show_page(path, self.current_page_id in pages.favorites)
        for button, step in ((self.top_bar.back, -1), (self.top_bar.forward, 1)):
            button.Enable(self.next_place(step) is not None)
            button.Refresh()

    def pages_changed(self):
        """Sayfa listesi değişti. Açık sayfa baştan yüklenmez, yoksa geri alma geçmişi silinirdi."""
        self.save_now()    # yazılmakta olan ad, Store'daki eski adla ezilmesin
        self.sidebar.refresh()
        titles = self.sidebar.list.titles
        if self.current_page_id not in titles:
            self.open_page(next(iter(titles), None))
            return
        renamed = not self.dirty and titles[self.current_page_id] != self.title.strip()
        if renamed:
            self.title = titles[self.current_page_id]
            self.database_title.ChangeValue(self.title)
        if self.document and renamed:
            self.editor.show(self.document, self.title)
        elif self.document:
            self.editor.sync()    # adı değişen sayfalara giden bağlantılar yenilensin
        else:
            self.database_view.changed()    # satırlar kenar çubuğundan ya da çöpten değişmiş olabilir
        self._show_path()

    def next_place(self, step):
        """Geri (-1) ya da ileri (1) gidince visited içinde varılacak yer; silinmiş sayfalar atlanır. Yoksa None."""
        titles, i = self.sidebar.list.titles, self.place + step
        while 0 <= i < len(self.visited) and self.visited[i] not in titles:
            i += step
        return i if 0 <= i < len(self.visited) else None

    def go(self, step):
        place = self.next_place(step)
        if place is not None:
            old, self.place = self.place, place
            if not self.open_page(self.visited[place]):
                self.place = old

    # --- Kısayollar ve üst çubuk ---

    def focus_title(self):
        self.editor.title.SetFocus()

    def undo(self, name):
        """name: "Undo" ya da "Redo". Odak bir yazı kutusundaysa (sayfa adı, tablo hücresi) o kutunun yazısına uygulanır."""
        focus = wx.Window.FindFocus()
        if isinstance(focus, wx.TextCtrl) and not isinstance(focus.GetParent(), (BlockRow, SimpleTable)):
            getattr(focus, name)()
        elif self.editor.IsShown():    # görünmeyen sayfa değişmesin
            getattr(self.editor, name.lower())()

    def toggle_favorite(self):
        self.sidebar.toggle_favorite(self.current_page_id)

    def toggle_sidebar(self):
        self.sidebar.Show(not self.sidebar.IsShown())
        self.top_bar.show_sidebar.Show(not self.sidebar.IsShown())
        self.top_bar.Layout()
        self.Layout()

    def toggle_theme(self):
        """Pencereyi öbür renklerle baştan kurar: her parça rengini kurulurken alır."""
        self.commit()
        if not self.save_now():
            return
        self.settings.set("theme", "light" if self.settings.get("theme", "dark") == "dark" else "dark")
        self._remember()
        frame = MainFrame(self.store)
        frame.SetRect(self.GetRect())
        frame.Maximize(self.IsMaximized())
        frame.Show()
        self.Destroy()

    def _remember(self):
        """Sonraki açılış için açık dalları ve kenar çubuğunun genişliğini saklar."""
        self.settings.set("open", list(self.sidebar.list.open))
        self.settings.set("sidebar", self.sidebar.GetSize().width)

    def open_search(self):
        if not self.save_now():    # son yazılanlar da aransın
            return
        with QuickFind(self, self.store, self.sidebar.list) as dialog:
            dialog.ShowModal()
            page_id = dialog.page_id
        if page_id is not None:
            self.open_page(page_id)

    def _on_close(self, event):
        self.commit()
        if not self.save_now() and event.CanVeto():
            question = "Son değişiklikler kaydedilemedi. Yine de çıkmak istiyor musunuz?"
            if not ask(self, question, "Yine de çık"):
                event.Veto()
                return
        self.timer.Stop()
        self._remember()
        self.store.close()
        event.Skip()
