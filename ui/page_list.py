"""The page list in the sidebar: sections, nested pages and the buttons shown on hover."""

from dataclasses import dataclass

import wx

from ui.theme import GAP, ROW_HEIGHT, color_scrollbar, px
from ui.theme import THEME as theme
from ui.widgets import draw_icon, draw_round, draw_text, ui_font

FAVORITES, PRIVATE = "Favorites", "Private"
INDENT = px(12)  # each nested page starts this much further right
BUTTON = px(24)  # width of the "⋯", the "+" and the arrow
DRAG_START = 5  # moving the mouse this many pixels turns a click into dragging
ENTER = (wx.WXK_RETURN, wx.WXK_NUMPAD_ENTER)


@dataclass
class Row:
    kind: str  # "section", "page", or "empty" below a page that is open but has no subpages
    section: str
    id: int = None  # None in a section heading
    title: str = ""
    depth: int = 0
    icon: str = "page"

    @property
    def key(self):
        return self.section, self.id


class PageList(wx.VListBox):
    def __init__(self, parent, actions):
        """actions has open_page, add_page, rename_page, delete_page, move_page and page_menu."""
        super().__init__(parent, style=wx.BORDER_NONE | wx.WANTS_CHARS)
        self.actions = actions
        self.rows = []
        self.open = {(FAVORITES, None), (PRIVATE, None)}  # keys of the open sections and pages
        self.current = None  # the page open on the right
        self.hovered = wx.NOT_FOUND
        self.pressed = None  # the (position, point) pressed with the mouse
        self.dragging = False
        self.drop = None  # where it would be dropped: (position, before it?)
        self.title_box = None  # text box of the row being renamed
        self.show_pages([], [], set(), {})
        self.SetBackgroundColour(theme["side"])
        color_scrollbar(self, theme)
        self.Bind(wx.EVT_LEFT_DOWN, self.on_press)
        self.Bind(wx.EVT_LEFT_DCLICK, self.on_press)
        self.Bind(wx.EVT_LEFT_UP, self.on_release)
        self.Bind(wx.EVT_MOTION, self.on_motion)
        self.Bind(wx.EVT_LEAVE_WINDOW, lambda event: self.set_hovered(wx.NOT_FOUND))
        self.Bind(wx.EVT_MOUSE_CAPTURE_LOST, lambda event: self.end_drag())
        self.Bind(wx.EVT_CONTEXT_MENU, self.on_context)
        self.Bind(wx.EVT_KEY_DOWN, self.on_key)
        for kind in (wx.EVT_SET_FOCUS, wx.EVT_KILL_FOCUS):
            self.Bind(kind, self.on_focus)

    # --- Rows ---

    def show_pages(self, pages, favorites, databases, icons, locked=None):
        """pages: Store.pages().

        favorites: Store.favorites(); databases: ids of the pages that are databases; icons: {id:
        emoji}, the pages that have an icon; locked: ids of locked pages and subpages.
        """
        self.titles = {page_id: title for page_id, _, title, _ in pages}
        self.parents = {page_id: parent for page_id, parent, _, _ in pages}
        self.children = {}
        for page_id, parent, _, _ in pages:
            self.children.setdefault(parent, []).append(page_id)
        self.favorites = [page_id for page_id, _ in favorites]
        self.databases, self.icons = databases, icons
        self.locked = set(locked or ())
        self.build()

    def build(self):
        """Rebuilds the rows; the selected row stays selected if it is still in the list."""
        n = self.GetSelection()
        selected = self.rows[n].key if n != wx.NOT_FOUND else None
        self.rows = []
        for section, ids in ((FAVORITES, self.favorites), (PRIVATE, self.children.get(None, []))):
            if ids or section == PRIVATE:
                self.rows.append(Row("section", section, title=section))
                if (section, None) in self.open:
                    self.add_rows(section, ids, 0)
        self.SetItemCount(len(self.rows))
        self.SetSelection(self.find(selected))
        self.Refresh()

    def add_rows(self, section, ids, depth):
        for page_id in ids:
            self.rows.append(
                Row("page", section, page_id, self.titles[page_id], depth, self.icon(page_id))
            )
            # The rows of a database are not in the list
            if (section, page_id) in self.open and page_id not in self.databases:
                if page_id in self.children:
                    self.add_rows(section, self.children[page_id], depth + 1)
                else:
                    self.rows.append(Row("empty", section, page_id, "No pages inside", depth + 1))

    def find(self, key):
        return next((n for n, row in enumerate(self.rows) if row.key == key), wx.NOT_FOUND)

    def icon(self, page_id):
        if page_id in self.locked:
            return "lock"
        return self.icons.get(page_id) or ("database" if page_id in self.databases else "page")

    def path(self, page_id):
        """The ids of the pages from the top level down to this one."""
        found = []
        while page_id is not None:
            found.insert(0, page_id)
            page_id = self.parents.get(page_id)
        return found

    def show_current(self, page_id):
        """Marks the open page and opens its parents if they are closed.

        For a database row, marks the database.
        """
        page_id = next(
            (parent for parent in self.path(page_id) if parent in self.databases), page_id
        )
        self.current = page_id
        self.open.update((PRIVATE, parent) for parent in self.path(page_id)[:-1])
        self.build()
        n = self.GetSelection()
        if n == wx.NOT_FOUND or self.rows[n].id != page_id:
            self.SetSelection(self.find((PRIVATE, page_id)))

    def set_title(self, page_id, title):
        """The row changes too while the title is typed in the editor."""
        self.titles[page_id] = title
        self.build()

    def toggle(self, row):
        self.open ^= {row.key}  # removes it if present, adds it otherwise
        self.build()

    # --- Drawing ---

    def OnMeasureItem(self, n):
        return ROW_HEIGHT

    def OnDrawBackground(self, dc, rect, n):
        pass  # OnDrawItem draws the background

    def OnDrawItem(self, dc, rect, n):
        row = self.rows[n]
        box = wx.Rect(rect.x + GAP, rect.y, rect.width - 2 * GAP, rect.height - 1)
        hovered = n == self.hovered and not self.dragging
        lit = hovered or (self.IsSelected(n) and self.HasFocus())
        current = row.kind == "page" and row.id == self.current
        if self.drop == (n, False):
            draw_round(dc, box, px(6), theme["drop"])
        elif current or (lit and row.kind != "empty"):
            draw_round(dc, box, px(6), theme["side_select"])
        if self.drop == (n, True):
            draw_round(dc, wx.Rect(box.x, box.y, box.width, px(4)), 1, theme["accent"])

        x = self.arrow_x(row)
        right = box.x + box.width
        if hovered and row.kind != "empty":
            for name in self.buttons(row):
                right -= BUTTON
                draw_icon(dc, name, wx.Rect(right, box.y, BUTTON, box.height), theme["faint"])
        if row.kind == "page":
            name = (
                row.icon
                if not lit or row.id in self.databases
                else "down"
                if row.key in self.open
                else "right"
            )
            draw_icon(dc, name, wx.Rect(x, box.y, BUTTON, box.height), theme["faint"])
        if row.kind != "section":
            x += BUTTON + px(4)
        dc.SetFont(ui_font(9, 500) if row.kind == "section" else ui_font(weight=500))
        dc.SetTextForeground(
            theme[
                "side_text_select" if current else "side_text" if row.kind == "page" else "faint"
            ]
        )
        draw_text(dc, row.title or "Untitled", wx.Rect(x, box.y, right - x - px(4), box.height))

    def arrow_x(self, row):
        return GAP + (px(8) if row.kind == "section" else px(4) + row.depth * INDENT)

    def buttons(self, row):
        """The buttons at the right of the row, from right to left."""
        if row.kind == "page":
            return ["more"] if row.id in self.locked else ["add", "more"]
        return ["add"] if row.key == (PRIVATE, None) else []

    def part_at(self, n, x):
        """The part of the row at x: "add", "more", "arrow" or ""."""
        row = self.rows[n]
        i = (self.GetClientSize().width - GAP - x) // BUTTON
        if 0 <= i < len(self.buttons(row)):
            return self.buttons(row)[i]
        if (
            row.kind == "page"
            and row.id not in self.databases
            and 0 <= x - self.arrow_x(row) < BUTTON
        ):
            return "arrow"
        return ""

    # --- Mouse ---

    def set_hovered(self, n):
        if n != self.hovered:
            self.hovered = n
            self.Refresh()

    def on_focus(self, event):
        event.Skip()
        self.Refresh()

    def on_press(self, event):
        event.Skip()  # VListBox selects the row
        n = self.VirtualHitTest(event.GetPosition().y)
        self.pressed = (n, event.GetPosition()) if n != wx.NOT_FOUND else None

    def on_motion(self, event):
        point = event.GetPosition()
        self.set_hovered(self.VirtualHitTest(point.y))
        if not self.pressed or not event.LeftIsDown():
            return
        n, start = self.pressed
        moved = max(abs(point.x - start.x), abs(point.y - start.y))
        if (
            not self.dragging
            and moved >= DRAG_START
            and self.rows[n].kind == "page"
            and self.rows[n].section == PRIVATE
            and self.rows[n].id not in self.locked
        ):
            self.dragging = True
            self.CaptureMouse()  # so that the release also arrives outside the window
        if self.dragging:
            if point.y < ROW_HEIGHT:
                self.ScrollRows(-1)
            elif point.y > self.GetClientSize().height - ROW_HEIGHT:
                self.ScrollRows(1)
            self.drop = self.drop_at(point)
            self.Refresh()

    def drop_at(self, point):
        """A row means "into it", its top third "before it".

        None where dropping is not possible.
        """
        n = self.VirtualHitTest(point.y)
        if not self.GetClientRect().Contains(point):
            return None
        if n == wx.NOT_FOUND:
            return n, False  # the space below the list: the end of the top level
        row = self.rows[n]
        if row.section != PRIVATE or self.rows[self.pressed[0]].id in self.path(row.id):
            return None  # a page cannot go below itself or its own subpage
        top = sum(self.OnGetRowHeight(i) for i in range(self.GetVisibleRowsBegin(), n))
        before = row.kind == "page" and point.y - top < ROW_HEIGHT // 3
        if (not before and row.id in self.locked) or (
            before and self.parents.get(row.id) in self.locked
        ):
            return None
        return n, before

    def on_release(self, event):
        event.Skip()
        pressed, dragging, drop = self.pressed, self.dragging, self.drop
        self.end_drag()
        if dragging and drop:
            n, before = drop
            row = self.rows[n] if n != wx.NOT_FOUND else Row("section", PRIVATE)
            if before:
                self.actions.move_page(self.rows[pressed[0]].id, self.parents[row.id], row.id)
            else:
                self.open.add((PRIVATE, row.id))  # so that the moved page is visible
                self.actions.move_page(self.rows[pressed[0]].id, row.id)
        elif pressed and not dragging and self.VirtualHitTest(event.GetPosition().y) == pressed[0]:
            self.click(pressed[0], self.part_at(pressed[0], event.GetPosition().x))

    def end_drag(self):
        self.pressed = self.drop = None
        self.dragging = False
        if self.HasCapture():
            self.ReleaseMouse()
        self.Refresh()

    def click(self, n, part=""):
        row = self.rows[n]
        if part == "add":
            self.open.add(row.key)
            self.actions.add_page(row.id)
        elif part == "more":
            self.actions.page_menu(row.id)
        elif part == "arrow" or row.kind == "section":
            self.toggle(row)
        elif row.kind == "page":
            self.actions.open_page(row.id)

    def on_context(self, event):
        point = event.GetPosition()
        if point != wx.DefaultPosition:  # the selected row is used when opened with the keyboard
            self.SetSelection(self.VirtualHitTest(self.ScreenToClient(point).y))
        n = self.GetSelection()
        if n != wx.NOT_FOUND and self.rows[n].kind == "page":
            self.actions.page_menu(self.rows[n].id)

    # --- Keyboard; VListBox handles the up and down arrows ---

    def on_key(self, event):
        key, n = event.GetKeyCode(), self.GetSelection()
        if key == wx.WXK_ESCAPE and self.dragging:
            self.end_drag()
            return
        if n == wx.NOT_FOUND or event.HasAnyModifiers() or self.rows[n].kind == "empty":
            event.Skip()
            return
        row = self.rows[n]
        if key in ENTER:
            self.click(n)
        elif (key == wx.WXK_RIGHT and row.key not in self.open) or (
            key == wx.WXK_LEFT and row.key in self.open
        ):
            self.toggle(row)
        elif key == wx.WXK_LEFT and row.depth:
            self.SetSelection(self.find((row.section, self.parents[row.id])))
        elif key == wx.WXK_F2 and row.id is not None and row.id not in self.locked:
            self.edit_title(row.id)
        elif key == wx.WXK_DELETE and row.id is not None:
            self.actions.delete_page(row.id, confirm=True)
        else:
            event.Skip()

    # --- Renaming ---

    def edit_title(self, page_id):
        """Opens a text box over the row: Enter or clicking elsewhere saves, Esc cancels."""
        n = self.GetSelection()
        if n == wx.NOT_FOUND or self.rows[n].id != page_id:
            n = next((i for i, row in enumerate(self.rows) if row.id == page_id), None)
            if n is None:
                self.show_current(page_id)
                n = self.GetSelection()
            self.SetSelection(n)  # scrolls there if it is not visible
        x = self.arrow_x(self.rows[n]) + BUTTON
        y = sum(self.OnGetRowHeight(i) for i in range(self.GetVisibleRowsBegin(), n))
        size = (self.GetClientSize().width - x - GAP, ROW_HEIGHT - 2)
        self.title_box = wx.TextCtrl(
            self, value=self.titles[page_id], pos=(x, y), size=size, style=wx.TE_PROCESS_ENTER
        )
        self.title_box.SetFont(ui_font())
        self.title_box.SetBackgroundColour(theme["search"])
        self.title_box.SetForegroundColour(theme["search_text"])
        self.title_box.Bind(wx.EVT_TEXT_ENTER, lambda event: self.end_edit(page_id, True))
        self.title_box.Bind(wx.EVT_KEY_DOWN, lambda event: self.on_title_key(event, page_id))
        self.title_box.Bind(
            wx.EVT_KILL_FOCUS, lambda event: (event.Skip(), self.end_edit(page_id, True))
        )
        self.title_box.SelectAll()
        self.title_box.SetFocus()

    def on_title_key(self, event, page_id):
        if event.GetKeyCode() == wx.WXK_ESCAPE:
            self.end_edit(page_id, False)
        else:
            event.Skip()

    def end_edit(self, page_id, save):
        # The box loses focus while closing, and this is called a second time
        if not self.title_box:
            return
        box, self.title_box = self.title_box, None
        title = box.GetValue().strip()
        had_focus = box.HasFocus()
        box.Hide()
        wx.CallAfter(box.Destroy)  # let the box's own event end
        if had_focus:
            self.SetFocus()
        if save and title != self.titles[page_id]:
            self.actions.rename_page(page_id, title)
