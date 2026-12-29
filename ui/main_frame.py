import sys
from contextlib import suppress

import wx

from core.document import Document
from core.history import History
from core.images import Images
from core.links import backlinks
from core.page_look import Look, LookStore
from core.password import PasswordStore
from core.settings import Settings
from core.store import StoreError
from ui.block_row import BlockRow
from ui.database_view import SIDE, DatabaseView
from ui.dialogs import ask, show_error
from ui.editor import Editor
from ui.lock_view import LockView
from ui.menu import show_menu
from ui.page_head import PageHead
from ui.page_menu import PageMenu
from ui.quick_find import QuickFind
from ui.sidebar import Sidebar
from ui.simple_table import SimpleTable
from ui.theme import GAP, TITLE_SIZE, color_title_bar, px, use_theme
from ui.theme import THEME as theme
from ui.top_bar import TopBar
from ui.widgets import FlatButton, ui_font


class MainFrame(wx.Frame):
    AUTOSAVE_MS = 800
    RETRY_MS = 2000

    def __init__(self, store, locks=None):
        super().__init__(None, title="Notion Clone", size=(px(1200), px(800)))
        self.SetMinSize((px(640), px(420)))
        self.settings = Settings(store.db)
        use_theme(self.settings.get("theme", "dark"))
        color_title_bar(self)
        self.SetBackgroundColour(theme["back"])

        self.store = store
        self.history = History(store.db)
        self.looks, self.images = LookStore(store), Images(store.db)
        self.locks = locks or PasswordStore(store)
        self.look = Look()  # icon, cover and font of the open page
        self.current_page_id = None
        self.document = None
        # Title of the open page; newer than in Store while it is being typed
        self.title = ""
        self.dirty = False
        self._save_error_shown = False
        self.visited = []  # opened pages, for Alt+Left and Alt+Right
        self.place = -1  # where we are in visited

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
        self.database_view = DatabaseView(
            self.right_panel,
            store,
            self.open_page,
            self.pages_changed,
            self.page_icons,
            self.images,
            self.locks,
        )
        self.database_view.set_theme(theme)
        self.database_title = wx.TextCtrl(self.right_panel, style=wx.BORDER_NONE)
        self.database_title.SetFont(ui_font(TITLE_SIZE, 700))
        self.database_title.SetBackgroundColour(theme["back"])
        self.database_title.SetForegroundColour(theme["text"])
        self.database_title.SetHint("Untitled")
        self.database_title.SetMargins(0)  # lines up with the left edge of the table
        self.database_title.Bind(wx.EVT_TEXT, self._on_database_title)
        self.database_head = PageHead(self.right_panel, self, self.database_title, SIDE, SIDE + 10)
        self.empty = self._build_empty()
        self.lock_view = LockView(self.right_panel, self._on_unlock)

        right_sizer = wx.BoxSizer(wx.VERTICAL)
        right_sizer.Add(self.top_bar, 0, wx.EXPAND)
        right_sizer.Add(self.database_head, 0, wx.EXPAND)
        right_sizer.Add(self.database_title, 0, wx.EXPAND | wx.LEFT | wx.RIGHT, SIDE)
        for view in (self.editor, self.database_view, self.empty, self.lock_view):
            right_sizer.Add(view, 1, wx.EXPAND)
        self.right_panel.SetSizer(right_sizer)
        sizer = wx.BoxSizer(wx.HORIZONTAL)
        sizer.Add(self.sidebar, 0, wx.EXPAND)
        sizer.Add(self.right_panel, 1, wx.EXPAND)
        self.SetSizer(sizer)
        self._build_shortcuts()
        if sys.platform == "darwin":  # a Mac shows Quit, with Cmd+Q, only next to a menu bar
            self.SetMenuBar(wx.MenuBar())
            # Without this, Quit ends the program before the latest text is saved
            self.Bind(wx.EVT_MENU, lambda event: self.Close(), id=wx.ID_EXIT)

        self.sidebar.list.open |= {tuple(key) for key in self.settings.get("open", [])}
        self.sidebar.refresh()
        titles, last = self.page_titles(), self.settings.get("page", None)
        self.open_page(last if last in titles else next(iter(titles), None))

    def _build_empty(self):
        """The text and button shown when there are no pages."""
        panel = wx.Panel(self.right_panel)
        text = wx.StaticText(panel, label="No pages yet")
        text.SetFont(ui_font())
        text.SetForegroundColour(theme["faint"])
        button = FlatButton(panel, "New page", "add")
        button.Bind(wx.EVT_BUTTON, lambda event: self.sidebar.add_page())
        sizer = wx.BoxSizer(wx.VERTICAL)
        sizer.AddStretchSpacer()
        sizer.Add(text, 0, wx.ALIGN_CENTRE)
        sizer.Add(button, 0, wx.ALIGN_CENTRE | wx.TOP, GAP)
        sizer.AddStretchSpacer()
        panel.SetSizer(sizer)
        return panel

    def _build_shortcuts(self):
        """The program has no menus of its own, so the shortcuts are bound to the window."""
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
            command_id = wx.NewIdRef()
            self.Bind(wx.EVT_MENU, lambda event, action=action: action(), id=command_id)
            entries.append(wx.AcceleratorEntry(flags, key, command_id))
        self.SetAcceleratorTable(wx.AcceleratorTable(entries))

    # --- The "pages" functions used by the editor ---

    def page_titles(self):
        return {page_id: title for page_id, _, title, _ in self.store.pages()}

    def page_icons(self):
        return self.sidebar.list.icons

    def set_look(self, look):
        """Changes the icon, cover or font of the open page and saves it."""
        self.look = look
        self.sidebar.change(self.looks.save, self.current_page_id, look)
        if self.document:
            self.editor.set_look(look)
        else:
            self.database_head.show(look)
        self.right_panel.Layout()

    def create_page(self, title):
        """Adds a page below the open one.

        Reports an error and raises it again, so that the editor adds no link.
        """
        self.save_now()
        try:
            page_id = self.store.add_page(self.current_page_id, title)
        except StoreError as err:
            show_error(self, f"Could not add the page: {err}")
            raise
        self.sidebar.refresh()
        return page_id

    def property_row(self):
        """The database that the open page is a row of: (its id, its settings, row), or None."""
        data = self.database_view.data
        parent = next(
            (
                parent
                for page_id, parent, *_ in self.store.pages()
                if page_id == self.current_page_id
            ),
            None,
        )
        database = data.load(parent)
        if not database:
            return None
        return (
            parent,
            database,
            next(row for row in data.rows(parent) if row.id == self.current_page_id),
        )

    def commit(self):
        """A half-typed cell or property must not be lost; returns False if saving one failed."""
        return self.database_view.commit() and self.editor.commit()

    def backlinks(self):
        return [
            pair
            for pair in backlinks(self.store.db, self.current_page_id)
            if self.locks.locked_ancestor(pair[0]) is None
        ]

    def _on_database_title(self, event):
        # Windows also sends this event when the text color changes; the title is the same then
        if self.database_title.GetValue() != self.title:
            self.set_title(self.database_title.GetValue())

    def set_title(self, title):
        """Called while the page title is typed; it reaches Store with the automatic save."""
        self.title = title
        self.sidebar.list.set_title(self.current_page_id, title)
        self._show_path()
        self.on_editor_change()

    # --- Saving ---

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
            if self.document:  # on a database page only the title changes
                self.document.end_typing()
                self.store.save_blocks(self.current_page_id, self.document.blocks)
            self.store.rename_page(self.current_page_id, self.title.strip())
        except StoreError as err:
            self.top_bar.set_error("Could not save, trying again")
            self.timer.StartOnce(self.RETRY_MS)
            if not self._save_error_shown:
                self._save_error_shown = True
                show_error(
                    self,
                    f"Could not save the note ({err}).\n"
                    "Your text is still on the screen; saving will be tried again automatically.",
                )
            return False
        self.dirty = False
        self._save_error_shown = False
        self.top_bar.set_error("")
        self._add_version()
        return True

    def _add_version(self):
        if not self.document:
            return
        # The page itself is saved; the version is tried again on the next save
        with suppress(StoreError):
            self.history.add(self.current_page_id, self.document.blocks)

    # --- Opening pages ---

    def is_database(self, page_id):
        return self.database_view.data.load(page_id) is not None

    def open_page(self, page_id):
        """Opens the page.

        If it cannot be opened, the old page stays on the screen and it returns False.
        """
        if not self.commit() or not self.save_now():
            return False
        try:
            titles = self.page_titles()
            if page_id is not None and page_id not in titles:
                show_error(self, "This page has been deleted.")
                return False
            locked_by = self.locks.locked_ancestor(page_id)
            if locked_by is not None:
                self.current_page_id = page_id
                self.title = titles.get(page_id, "")
                self.look = Look()
                self.document = None
                self._show_view(self.lock_view)
                lock_title = titles.get(locked_by, "") if locked_by != page_id else None
                self.lock_view.show_page(self.title, lock_title)
                self._finish_open(page_id)
                return True
            blocks = self.store.load_blocks(page_id)
            is_database = self.is_database(page_id)
            look = self.looks.load(page_id)
        except StoreError as err:
            show_error(self, f"Could not read the page: {err}")
            return False
        # Only reached if reading succeeded: otherwise the old text would be saved over the new
        # page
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
        self._finish_open(page_id)
        return True

    def _finish_open(self, page_id):
        if page_id is not None and self.visited[self.place : self.place + 1] != [page_id]:
            self.place += 1
            self.visited[self.place :] = [page_id]
        if page_id is not None:  # also when going back or forward
            # The page is already on the screen; at worst the next start opens an older one
            with suppress(StoreError):
                self.settings.set("page", page_id)
                self.store.mark_opened(page_id)
        self.sidebar.list.show_current(page_id)
        self._show_path()

    def _on_unlock(self, password):
        locked_by = self.locks.locked_ancestor(self.current_page_id)
        if locked_by is None:
            self.open_page(self.current_page_id)
            return
        if self.locks.unlock(locked_by, password):
            self.sidebar.refresh()
            self.open_page(self.current_page_id)
        else:
            self.lock_view.set_error("Incorrect password.")

    def lock_page(self, page_id=None):
        page_id = self.current_page_id if page_id is None else page_id
        if page_id is None or not self.commit() or not self.save_now():
            return
        self.locks.lock(page_id)
        self.sidebar.refresh()
        current = self.current_page_id
        if current is not None and self.locks.locked_ancestor(current) is not None:
            self.open_page(current)
        else:
            if self.database_view.IsShown():
                self.database_view.refresh()
            self._show_path()

    def lock_all(self):
        if not self.commit() or not self.save_now():
            return
        self.locks.lock_all()
        self.sidebar.refresh()
        current = self.current_page_id
        if current is not None and self.locks.locked_ancestor(current) is not None:
            self.open_page(current)
        else:
            if self.database_view.IsShown():
                self.database_view.refresh()
            self._show_path()

    def lock_action(self):
        page_id = self.current_page_id
        if page_id is None:
            return
        if self.locks.locked_ancestor(page_id) is not None:
            self.lock_view.focus_box()
            return
        if self.locks.is_protected(page_id):
            show_menu(
                self,
                [
                    ("Lock now", lambda: self.lock_page(page_id), "lock"),
                    ("Change password…", lambda: self.page_menu.change_password(page_id), "edit"),
                    ("Remove password…", lambda: self.page_menu.remove_password(page_id), "close"),
                ],
            )
            return
        ancestor = self.locks.protected_ancestor(page_id)
        if ancestor is not None:
            name = self.page_titles().get(ancestor, "").strip() or "Untitled"
            show_menu(
                self,
                [
                    (f"Lock '{name}' now", lambda: self.lock_page(ancestor), "lock"),
                    None,
                    (
                        "Set password for this page…",
                        lambda: self.page_menu.set_password(page_id),
                        "lock",
                    ),
                ],
            )
            return
        self.page_menu.set_password(page_id)

    def _show_view(self, shown):
        for view in (self.editor, self.database_view, self.empty, self.lock_view):
            view.Show(view == shown)
        self.database_title.Show(shown == self.database_view)
        self.database_head.Show(shown == self.database_view)
        self.right_panel.Layout()

    def _show_path(self):
        pages = self.sidebar.list
        page_id = self.current_page_id
        path = [(pid, pages.titles[pid], pages.icon(pid)) for pid in pages.path(page_id)]
        lock_state, lock_tip = "", ""
        if page_id is not None:
            if self.locks.locked_ancestor(page_id) is not None:
                lock_state, lock_tip = "locked", "Page is locked"
            elif self.locks.is_protected(page_id):
                lock_state, lock_tip = "unlocked", "Password options"
            else:
                ancestor = self.locks.protected_ancestor(page_id)
                if ancestor is not None:
                    name = pages.titles.get(ancestor, "").strip() or "Untitled"
                    lock_state = "inherited"
                    lock_tip = f"Protected by '{name}'"
        self.top_bar.show_page(path, page_id in pages.favorites, lock_state, lock_tip)
        for button, step in ((self.top_bar.back, -1), (self.top_bar.forward, 1)):
            button.Enable(self.next_place(step) is not None)
            button.Refresh()

    def pages_changed(self):
        """The page list changed.

        The open page is not reloaded, or its undo history would be lost.
        """
        self.save_now()  # the title being typed must not be overwritten by the old one in Store
        self.sidebar.refresh()
        titles = self.sidebar.list.titles
        if self.current_page_id not in titles:
            self.open_page(next(iter(titles), None))
            return
        renamed = not self.dirty and titles[self.current_page_id] != self.title.strip()
        if renamed:
            self.title = titles[self.current_page_id]
            self.database_title.ChangeValue(self.title)
        if self.lock_view.IsShown() and renamed:
            locked_by = self.locks.locked_ancestor(self.current_page_id)
            lock_title = (
                titles.get(locked_by, "")
                if locked_by is not None and locked_by != self.current_page_id
                else None
            )
            self.lock_view.show_page(self.title, lock_title)
        elif self.document and renamed:
            self.editor.show(self.document, self.title)
        elif self.document:
            self.editor.sync()  # refreshes links to pages whose title changed
        elif self.database_view.IsShown():
            # Rows may have been changed from the sidebar or the trash
            self.database_view.changed()
        self._show_path()

    def next_place(self, step):
        """The place in visited reached by going back (-1) or forward (1).

        Skips deleted pages. None if there is none.
        """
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

    # --- Shortcuts and top bar ---

    def focus_title(self):
        self.editor.title.SetFocus()

    def undo(self, name):
        """name: "Undo" or "Redo".

        If a text box has the focus (page title, table cell), it applies to that box.
        """
        focus = wx.Window.FindFocus()
        if isinstance(focus, wx.TextCtrl) and not isinstance(
            focus.GetParent(), (BlockRow, SimpleTable)
        ):
            getattr(focus, name)()
        elif self.editor.IsShown():  # a page that is not visible must not change
            getattr(self.editor, name.lower())()

    def toggle_favorite(self):
        self.sidebar.toggle_favorite(self.current_page_id)

    def toggle_sidebar(self):
        self.sidebar.Show(not self.sidebar.IsShown())
        self.top_bar.show_sidebar.Show(not self.sidebar.IsShown())
        self.top_bar.Layout()
        self.Layout()

    def toggle_theme(self):
        """Rebuilds the window in the other colors.

        Each part takes its color when it is created.
        """
        if not self.commit() or not self.save_now():
            return
        try:
            self.settings.set(
                "theme", "light" if self.settings.get("theme", "dark") == "dark" else "dark"
            )
        except StoreError as err:
            show_error(self, f"Could not change the theme: {err}")
            return
        self._remember()
        frame = MainFrame(self.store, locks=self.locks)
        frame.continue_from(self)
        frame.SetRect(self.GetRect())
        frame.Maximize(self.IsMaximized())
        frame.Show()
        self.Destroy()

    def continue_from(self, old):
        """Takes over the open page of the old window with its undo steps and visited pages."""
        if self.current_page_id != old.current_page_id:
            self.open_page(old.current_page_id)
        self.visited, self.place = old.visited, old.place
        if old.document:
            self.document = old.document
            self.editor.show(self.document, self.title)
        self._show_path()  # the back and forward buttons

    def _remember(self):
        """Saves the open branches and the sidebar width for the next start.

        If that fails they are lost, which must not keep the window from closing.
        """
        with suppress(StoreError):
            self.settings.set("open", list(self.sidebar.list.open))
            self.settings.set("sidebar", self.sidebar.GetSize().width)

    def open_search(self):
        if not self.save_now():  # so that the latest text is searched too
            return
        with QuickFind(self, self.store, self.sidebar.list, self.locks) as dialog:
            dialog.ShowModal()
            page_id = dialog.page_id
        if page_id is not None:
            self.open_page(page_id)

    def _on_close(self, event):
        committed = self.commit()
        if not (self.save_now() and committed) and event.CanVeto():
            question = "The latest changes could not be saved. Do you still want to exit?"
            if not ask(self, question, "Exit anyway"):
                event.Veto()
                return
        self.timer.Stop()
        self.database_view.timer.Stop()
        self._remember()
        self.store.close()
        event.Skip()
