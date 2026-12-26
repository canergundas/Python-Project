import wx

from core.store import StoreError
from ui.dialogs import ask, show_error
from ui.menu import show_menu
from ui.page_list import PageList
from ui.theme import GAP, ROW_HEIGHT, SIDEBAR_WIDTH, px
from ui.theme import THEME as theme
from ui.trash_dialog import TrashDialog
from ui.widgets import FlatButton, draw_round, draw_text, ui_font

NAME = "Notion Clone"
NARROWEST, WIDEST = px(200), px(480)  # limits of the width while dragging


class Workspace(wx.Panel):
    """The left of the top row: the letter box and the name of the program."""

    def __init__(self, parent):
        super().__init__(parent, size=(-1, ROW_HEIGHT))
        self.SetBackgroundStyle(wx.BG_STYLE_PAINT)
        self.Bind(wx.EVT_PAINT, self.on_paint)

    def on_paint(self, event):
        dc = wx.AutoBufferedPaintDC(self)
        dc.SetBackground(wx.Brush(theme["side"]))
        dc.Clear()
        width, height = self.GetClientSize()
        box = wx.Rect(px(8), (height - px(20)) // 2, px(20), px(20))
        draw_round(dc, box, px(4), theme["gray_back"])
        dc.SetFont(ui_font(9, 600))
        dc.SetTextForeground(theme["side_text"])
        draw_text(dc, NAME[0], box, wx.ALIGN_CENTRE_HORIZONTAL)
        dc.SetFont(ui_font(weight=600))
        dc.SetTextForeground(theme["side_text_select"])
        draw_text(dc, NAME, wx.Rect(px(36), 0, width - px(36), height))


class Edge(wx.Panel):
    """The right edge of the sidebar; dragging it changes the width."""

    def __init__(self, parent):
        super().__init__(parent, size=(px(4), -1))
        self.SetCursor(wx.Cursor(wx.CURSOR_SIZEWE))
        self.set_lit(False)
        self.Bind(wx.EVT_ENTER_WINDOW, lambda event: self.set_lit(True))
        self.Bind(wx.EVT_LEAVE_WINDOW, lambda event: self.set_lit(self.HasCapture()))
        self.Bind(wx.EVT_LEFT_DOWN, lambda event: self.CaptureMouse())
        self.Bind(wx.EVT_MOTION, self.on_motion)
        self.Bind(wx.EVT_LEFT_UP, self.on_release)
        self.Bind(wx.EVT_MOUSE_CAPTURE_LOST, lambda event: self.set_lit(False))

    def set_lit(self, lit):
        self.SetBackgroundColour(theme["line" if lit else "side"])
        self.Refresh()

    def on_motion(self, event):
        if self.HasCapture():
            self.GetParent().set_width(self.GetPosition().x + event.GetPosition().x)

    def on_release(self, event):
        if self.HasCapture():
            self.ReleaseMouse()
        self.set_lit(False)


class Sidebar(wx.Panel):
    def __init__(self, parent, store, frame):
        """frame: the main window; its functions to open, save and refresh pages are used."""
        super().__init__(parent)
        self.set_width(frame.settings.get("sidebar", SIDEBAR_WIDTH))
        self.SetBackgroundColour(theme["side"])
        self.store = store
        self.frame = frame

        top = wx.BoxSizer(wx.HORIZONTAL)
        top.Add(Workspace(self), 1, wx.ALIGN_CENTRE_VERTICAL)
        top.Add(self.button("", "hide", frame.toggle_sidebar, "Hide sidebar (Ctrl+\\)"))
        top.Add(self.button("", "edit", self.add_page, "New page (Ctrl+N)"))
        search = self.button("Search", "search", frame.open_search, "Search pages (Ctrl+K)")
        settings = self.button("Settings", "settings", self.open_settings)
        trash = self.button("Trash", "trash", self.open_trash)
        self.list = PageList(self, self)

        sizer = wx.BoxSizer(wx.VERTICAL)
        sizer.Add(top, 0, wx.EXPAND | wx.ALL, GAP)
        sizer.Add(search, 0, wx.EXPAND | wx.LEFT | wx.RIGHT, GAP)
        sizer.AddSpacer(GAP)
        sizer.Add(self.list, 1, wx.EXPAND)
        sizer.Add(settings, 0, wx.EXPAND | wx.LEFT | wx.TOP | wx.RIGHT, GAP)
        sizer.Add(trash, 0, wx.EXPAND | wx.LEFT | wx.BOTTOM | wx.RIGHT, GAP)
        outer = wx.BoxSizer(wx.HORIZONTAL)
        outer.Add(sizer, 1, wx.EXPAND)
        outer.Add(Edge(self), 0, wx.EXPAND)
        self.SetSizer(outer)

    def set_width(self, width):
        self.SetMinSize((min(max(width, NARROWEST), WIDEST), -1))
        self.GetParent().Layout()

    def button(self, label, icon, action, tip=""):
        button = FlatButton(self, label, icon)
        button.color = "side_text"
        button.set_theme(theme, "side")
        button.SetToolTip(tip)
        button.Bind(wx.EVT_BUTTON, lambda event: action())
        return button

    def refresh(self):
        pages = self.store.pages()
        databases = {row[0] for row in pages if self.frame.is_database(row[0])}
        locked = {
            row[0] for row in pages if self.frame.locks.locked_ancestor(row[0]) is not None
        }
        self.list.show_pages(
            pages, self.store.favorites(), databases, self.store.icons(), locked
        )

    def change(self, action, *values):
        """Saves the open page, performs the Store operation and refreshes the list.

        Reports an error and returns None.
        """
        if not self.frame.save_now():
            return None
        try:
            result = action(*values)
        except (StoreError, ValueError) as err:
            show_error(self, f"The operation failed: {err}")
            return None
        self.frame.pages_changed()
        return result

    # --- Page operations; called by PageList, the top bar and shortcuts ---

    def open_page(self, page_id):
        self.frame.open_page(page_id)

    def add_page(self, parent_id=None):
        if parent_id is not None and self.frame.locks.locked_ancestor(parent_id) is not None:
            show_error(self, "Unlock this page before adding subpages.")
            return
        page_id = self.change(self.store.add_page, parent_id, "")
        if page_id is not None:
            self.frame.open_page(page_id)
            self.frame.focus_title()

    def rename_page(self, page_id, title):
        if self.frame.locks.locked_ancestor(page_id) is not None:
            show_error(self, "Unlock this page before renaming it.")
            return
        self.change(self.store.rename_page, page_id, title)

    def move_page(self, page_id, parent_id, *before):
        locks = self.frame.locks
        if locks.has_locked_in_subtree(page_id) or (
            parent_id is not None and locks.locked_ancestor(parent_id) is not None
        ):
            show_error(self, "Unlock locked pages before moving them.")
            return
        self.change(self.store.move_page, page_id, parent_id, *before)

    def duplicate_page(self, page_id):
        if self.frame.locks.has_locked_in_subtree(page_id):
            show_error(self, "Unlock this page and its locked subpages before duplicating.")
            return
        copy = self.change(
            self.store.duplicate_page,
            page_id,
            self.frame.database_view.data.copy,
            self.frame.looks.copy,
            self.frame.locks.copy,
        )
        if copy is not None:
            self.frame.open_page(copy)

    def toggle_favorite(self, page_id):
        self.change(self.store.set_favorite, page_id, page_id not in self.list.favorites)

    def delete_page(self, page_id, confirm=False):
        """The menu does not ask, because the trash can restore the page.

        The Delete key asks, as it can be hit by accident.
        """
        if self.frame.locks.has_locked_in_subtree(page_id):
            show_error(self, "Unlock this page and its locked subpages before moving to trash.")
            return
        title = self.list.titles[page_id].strip() or "Untitled"
        message = f"Move '{title}' and any pages inside it to the trash?"
        if not confirm or ask(self, message, "Move to trash"):
            self.change(self.store.trash_page, page_id)

    def page_menu(self, page_id):
        if self.frame.locks.locked_ancestor(page_id) is not None:
            show_menu(self, [("Unlock…", lambda: self.open_page(page_id), "unlock")])
            return
        favorite = page_id in self.list.favorites
        items = [
            (
                "Remove from favorites" if favorite else "Add to favorites",
                lambda: self.toggle_favorite(page_id),
                "star_on" if favorite else "star",
            ),
            None,
            ("Add page inside", lambda: self.add_page(page_id), "add"),
            ("Duplicate", lambda: self.duplicate_page(page_id), "copy"),
            ("Rename\tF2", lambda: self.list.edit_title(page_id), "edit"),
            None,
        ]
        if self.frame.locks.is_protected(page_id):
            items += [
                ("Lock now", lambda: self.frame.lock_page(page_id), "lock"),
                (
                    "Change password…",
                    lambda: self.frame.page_menu.change_password(page_id),
                    "edit",
                ),
                (
                    "Remove password…",
                    lambda: self.frame.page_menu.remove_password(page_id),
                    "close",
                ),
            ]
        else:
            items.append(
                ("Lock with password…", lambda: self.frame.page_menu.set_password(page_id), "lock")
            )
        items += [None, ("Move to trash\tDel", lambda: self.delete_page(page_id), "trash")]
        show_menu(self, items)

    def open_settings(self):
        dark = self.frame.settings.get("theme", "dark") == "dark"
        change = self.frame.toggle_theme
        items = [
            ("Appearance", None),
            ("Dark" + "\t✓" * dark, (lambda: None) if dark else change, "theme"),
            ("Light" + "\t✓" * (not dark), change if dark else (lambda: None), "sun"),
            None,
            ("Switch theme: Ctrl+Shift+L", None),
        ]
        if self.frame.locks.unlocked_ids():
            items += [None, ("Lock all locked pages", self.frame.lock_all, "lock")]
        show_menu(self, items)

    def open_trash(self):
        if not self.frame.save_now():
            return
        with TrashDialog(self.frame, self.store) as dialog:
            dialog.ShowModal()
            if dialog.changed:
                self.frame.pages_changed()
