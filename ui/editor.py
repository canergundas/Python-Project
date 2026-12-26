"""Shows the blocks of a page; manages the keyboard, focus, selection and dragging."""

import io
import sys
from dataclasses import replace

import wx
from wx.lib.scrolledpanel import ScrolledPanel

from core.document import ATOMIC, Block, Document
from core.links import fold
from core.markdown import blocks_to_markdown, from_markdown
from core.page_look import Look
from core.styles import BOLD, CODE, DIGITS, ITALIC, STRIKE, UNDERLINE, fill, letter_color
from core.table import NEW
from ui.block_menu import block_items, color_items, type_items
from ui.block_row import EDGE, BlockRow
from ui.dialogs import show_error
from ui.emoji_picker import pick_emoji
from ui.format_bar import FormatBar
from ui.menu import show_menu
from ui.page_head import PageHead
from ui.pictures import pick_image
from ui.properties import PropertyPanel
from ui.slash_menu import ITEMS, PAGE_ITEMS, SlashMenu, find_items
from ui.text_box import GTK, TextBox, is_altgr
from ui.theme import (
    BODY_FONT,
    HANDLES_WIDTH,
    PAGE_FONTS,
    PAGE_TOP,
    PAGE_WIDTH,
    SMALL,
    THEME,
    TITLE_SIZE,
    color_scrollbar,
    face,
    px,
)
from ui.widgets import FlatButton

WIDE_SIDE = px(96)  # space at both sides when "Full width" is on
ENTER = (wx.WXK_RETURN, wx.WXK_NUMPAD_ENTER)
STEPS = {wx.WXK_UP: -1, wx.WXK_DOWN: 1}
TYPE_KEYS = dict(
    zip("012345678", ("text", "h1", "h2", "h3", "todo", "bullet", "number", "toggle", "code"))
)

# With Ctrl; strikethrough is Ctrl+Shift+S
STYLE_KEYS = {"B": BOLD, "I": ITALIC, "U": UNDERLINE, "E": CODE}


def count_equal_ends(old, new):
    """Returns how many items are equal at the start and at the end of two lists."""
    shorter = min(len(old), len(new))
    start = 0
    while start < shorter and old[start] == new[start]:
        start += 1
    end = 0
    while end < shorter - start and old[-1 - end] == new[-1 - end]:
        end += 1
    return start, end


class Editor(ScrolledPanel):
    def __init__(self, parent, on_change, pages=None, readonly=False):
        """Makes an empty editor.

        pages has page_titles(), page_icons(), open_page(id), create_page(title) -> id,
        set_title(title), property_row(), backlinks() -> [(id, title)] and the look of the page
        (look, set_look, images). Without it there are no page links and icons. readonly: only
        shows the page (for the version history).
        """
        super().__init__(parent, style=wx.WANTS_CHARS)
        self.on_change = on_change
        self.pages = pages
        self.readonly = readonly
        self.document = Document()
        self.theme = THEME
        self.room = 0  # the width the page may use
        self.rows = []  # one row for each block, in the same order
        self.selected = None  # (first, last) positions of the selected blocks
        self.anchor = 0  # the block where the selection started
        self.copied = ("", [])  # the text we last put on the clipboard, and its original blocks
        self.menu = SlashMenu(self, self.pick_from_menu)
        self.bar = FormatBar(self, self.bar_types, self.bar_style, self.bar_colors)
        self.menu_place = None  # the (block, start, end) place of the "/head" text
        self.menu_prefix = "/"  # the mark that opened the menu: "/" or "[["
        self.next_style = None  # the (block, cursor, style) of the next letter
        self.dragged = None  # the (first, last) positions being dragged
        self.drag_y = 0
        self.drop_line = wx.Panel(self, size=(-1, 3))
        self.drop_line.Hide()
        self.title = TextBox(self)  # the title of the page
        self.title.Bind(wx.EVT_TEXT, self.on_title)
        self.shown_title = ""
        self.title.Bind(wx.EVT_KEY_DOWN, self.on_title_key)
        self.title.Bind(wx.EVT_SET_FOCUS, self.on_title_focus)
        self.look = Look()
        # Cover and icon
        self.head = PageHead(self, pages, self.title) if pages and not readonly else None
        self.links = FlatButton(self, icon="link")  # the pages that link to this one
        self.links.Bind(wx.EVT_BUTTON, lambda event: self.open_backlinks())
        self.links.Hide()
        # If the page is a row of a database
        self.properties = PropertyPanel(self, pages) if pages and not readonly else None
        self.page = wx.BoxSizer(wx.VERTICAL)  # the rows are laid out here
        column = wx.BoxSizer(wx.VERTICAL)
        column.Add(self.title, 0, wx.EXPAND | wx.LEFT, HANDLES_WIDTH + EDGE)
        column.Add(self.links, 0, wx.LEFT, HANDLES_WIDTH + EDGE - px(6))
        if self.properties:
            column.Add(self.properties, 0, wx.EXPAND | wx.LEFT, HANDLES_WIDTH + EDGE)
        column.AddSpacer(px(12))
        column.Add(self.page, 0, wx.EXPAND)
        center = wx.BoxSizer(wx.HORIZONTAL)  # the space at the sides centers the page
        self.left_space = center.Add((0, 0))
        center.Add(column, 1)
        self.right_space = center.Add((0, 0))
        sizer = wx.BoxSizer(wx.VERTICAL)
        if self.head:
            sizer.Add(self.head, 0, wx.EXPAND)
        else:
            sizer.AddSpacer(PAGE_TOP)
        sizer.Add(center, 0, wx.EXPAND)
        sizer.AddSpacer(PAGE_TOP)
        self.SetSizer(sizer)
        self.SetupScrolling(scroll_x=False)
        self.Bind(wx.EVT_SIZE, self.on_size)
        self.Bind(wx.EVT_SCROLLWIN, lambda event: (event.Skip(), self.bar.Hide()))
        if not readonly:
            self.Bind(wx.EVT_KEY_DOWN, self.on_select_key)
            self.Bind(wx.EVT_LEFT_DOWN, self.on_empty_click)
            self.Bind(wx.EVT_MOTION, self.on_drag)
            self.Bind(wx.EVT_LEFT_UP, self.on_drop)
            self.Bind(wx.EVT_MOUSE_CAPTURE_LOST, lambda event: self.end_drag())
        self.set_theme(THEME)

    # --- Called from outside ---

    def show(self, document, title=None):
        """Without a title, the title box is not visible."""
        self.menu.Hide()
        self.end_drag()
        self.selected = self.next_style = None
        self.document = document
        self.title.Show(title is not None)
        self.shown_title = title or ""
        self.title.ChangeValue(self.shown_title)
        self.apply_look(self.pages.look if self.pages else Look())
        self.title.show_hint(False)
        links = self.pages.backlinks() if self.pages and not self.readonly else []
        self.links.set_label(f"{len(links)} backlink" + "s" * (len(links) != 1))
        self.links.Show(bool(links))
        if self.properties:
            self.properties.show()
        self.sync()
        self.Scroll(0, 0)

    def commit(self):
        """Saves a property value that is still being typed; returns False if that failed."""
        return not self.properties or self.properties.commit()

    def set_look(self, look):
        """The page's icon, cover, font, text size and width."""
        self.apply_look(look)
        self.show_blocks(range(len(self.rows)))
        self.fit_all()

    def apply_look(self, look):
        self.look = look
        if self.head:
            self.head.show(look)
        font = wx.FontInfo(TITLE_SIZE * (SMALL if look.small else 1)).FaceName(
            face(PAGE_FONTS.get(look.font, BODY_FONT))
        )
        self.title.SetFont(wx.Font(font.Bold()))
        self.title.paint("", self.theme)
        self.title.set_hint("Untitled", True, self.theme["faint"])
        self.place_sides()
        self.Layout()
        self.title.fit_height()

    def undo(self):
        self.go_back(self.document.undo)

    def redo(self):
        self.go_back(self.document.redo)

    def restore(self, blocks):
        """Restores an old version chosen in the history; Ctrl+Z undoes it."""
        self.menu.Hide()
        self.end_drag()
        self.document.replace_all(blocks)
        self.apply((0, 0))

    def set_theme(self, theme):
        self.theme = theme
        self.SetBackgroundColour(theme["back"])
        self.drop_line.SetBackgroundColour(theme["accent"])
        self.title.SetBackgroundColour(theme["back"])
        self.title.SetForegroundColour(theme["text"])
        self.title.paint("", theme)
        self.title.set_hint("Untitled", True, theme["faint"])
        if self.head:
            self.head.set_theme(theme)
            self.properties.set_theme(theme)
        self.menu.set_theme(theme)
        self.bar.theme = theme
        self.links.set_theme(theme)
        color_scrollbar(self, theme)
        self.show_blocks(range(len(self.rows)))
        self.Refresh()

    # --- Keeping the screen in line with the Document ---

    def sync(self):
        """Refreshes only the rows that changed, and returns the position of the first one."""
        if self.pages:
            self.document.set_titles(self.pages.page_titles())
        new = self.document.blocks
        old = [row.shown for row in self.rows]
        start, end = count_equal_ends(old, new)

        if not GTK:  # a frozen GTK text box cannot be measured
            self.Freeze()
        while len(self.rows) < len(new):
            self.add_row(len(self.rows) - end)
        while len(self.rows) > len(new):
            self.remove_row(len(self.rows) - end - 1)
        changed = set(range(start, len(new) - end))
        # The selection color can also go away from rows that did not change
        self.show_blocks(range(len(new)))
        visible = self.document.visible()
        icons = self.pages.page_icons() if self.pages else {}
        for i, row in enumerate(self.rows):
            row.set_marker(
                new[i],
                self.document.number(i) if new[i].type == "number" else 0,
                icons.get(new[i].page, ""),
            )
            if row.IsShown() != visible[i]:
                row.Show(visible[i])
                changed.add(i)
        self.Layout()  # the widths must be known first
        for i in changed:
            self.rows[i].Layout()
            self.rows[i].fit_height()  # the number of lines depends on the width
        self.place_rows()
        if self.IsFrozen():
            self.Thaw()
        if GTK and changed:  # new text boxes know their width only after this event
            wx.CallAfter(self.fit_all)
        return min(start, len(new) - 1)

    def show_blocks(self, numbers):
        first, end = 0, 0
        if self.selected:
            first, last = self.selected
            end = self.document.range_end(first, last)
        for i in numbers:
            self.rows[i].show(self.document.blocks[i], self.theme, first <= i < end, self.look)

    def add_row(self, i):
        row = BlockRow(self)
        self.rows.insert(i, row)
        self.page.Insert(i, row, 0, wx.EXPAND)
        if self.readonly:
            return
        row.box.Bind(wx.EVT_KEY_DOWN, self.on_key)
        row.box.Bind(wx.EVT_TEXT, self.on_text)
        row.box.Bind(wx.EVT_TEXT_PASTE, lambda event: self.paste_into_text(self.rows.index(row)))
        row.box.Bind(wx.EVT_TEXT_URL, self.on_link)
        row.box.Bind(wx.EVT_LEFT_DOWN, self.on_box_click)
        row.box.Bind(wx.EVT_SET_FOCUS, self.on_focus)
        row.box.Bind(wx.EVT_KILL_FOCUS, self.on_focus_lost)
        for kind in (wx.EVT_LEFT_UP, wx.EVT_KEY_UP):  # the selection is known only after these
            row.box.Bind(kind, lambda event: (event.Skip(), wx.CallAfter(self.update_bar, row)))
        row.marker.Bind(wx.EVT_LEFT_DOWN, self.on_marker_click)

    def remove_row(self, i):
        row = self.rows.pop(i)
        self.page.Detach(row)
        row.Hide()
        wx.CallAfter(row.Destroy)  # the row may be inside its own key event right now

    def place_rows(self):
        self.Layout()
        self.FitInside()  # sets the scroll area to the total height

    def on_size(self, event):
        event.Skip()
        room = self.room
        self.place_sides()
        # Only the height changed, or the scrollbar appeared: no need to measure the rows
        if self.room == room:
            wx.CallAfter(lambda: self and self.Layout())
        else:
            wx.CallAfter(self.fit_all)

    def place_sides(self):
        """Centers the page; in full width a fixed space stays at both sides.

        Space is always reserved for the scrollbar, so the rows keep their width when it appears.
        """
        self.room = room = self.GetSize().width - wx.SystemSettings.GetMetric(
            wx.SYS_VSCROLL_X, self
        )
        side = (room - PAGE_WIDTH) // 2
        if self.look.wide:
            side = min(side, WIDE_SIDE, room // 10)  # never wider than the normal margin
        side = max(HANDLES_WIDTH, side)
        # The handles are in the space to the left of the text
        self.left_space.AssignSpacer(side - HANDLES_WIDTH, 0)
        self.right_space.AssignSpacer(side + self.GetClientSize().width - room, 0)
        if self.head:
            self.head.set_left(side + EDGE)

    def fit_all(self):
        if not self:  # the window may have closed in the meantime
            return
        self.Layout()
        self.title.fit_height()
        for row in self.rows:
            row.fit_height()
        self.place_rows()

    # --- Focus and selection ---

    def focus(self, i, cursor):
        """Puts the cursor in the block. Blocks that cannot be typed in are selected instead."""
        if not self.rows[i].IsShown():
            i = self.document.neighbor(i, -1)
        if self.document.blocks[i].type in ATOMIC:
            self.select(i, i)
        else:
            self.clear_selection()
            box = self.rows[i].box
            box.SetFocus()
            box.set_cursor(cursor)
            self.scroll_to_cursor(box)

    def scroll_to_cursor(self, box):
        """Scrolls the page if the cursor is outside the visible area."""
        y = self.ScreenToClient(
            box.ClientToScreen(box.PositionToCoords(box.GetInsertionPoint()))
        ).y
        below = y + box.GetCharHeight() + px(12) - self.GetClientSize().height
        unit = self.GetScrollPixelsPerUnit()[1]
        if y < 0:
            self.Scroll(-1, self.GetViewStart()[1] + y // unit)
        elif below > 0:
            self.Scroll(-1, self.GetViewStart()[1] + below // unit + 1)

    def select(self, anchor, head):
        """Selects the blocks from anchor to head; the editor itself now receives the keys."""
        self.menu.Hide()
        self.anchor = anchor
        self.selected = (min(anchor, head), max(anchor, head))
        self.show_blocks(range(len(self.rows)))
        self.take_focus()
        self.ScrollChildIntoView(self.rows[head])

    def clear_selection(self):
        if self.selected:
            self.selected = None
            self.show_blocks(range(len(self.rows)))

    def on_focus(self, event):
        event.Skip()
        event.GetEventObject().show_hint(True)
        # So that it shows again after returning from the bar's menu
        wx.CallAfter(self.update_bar, event.GetEventObject().GetParent())
        # On returning to the window, Windows gives the focus to the box; the selection must
        # continue
        if self.selected:
            wx.CallAfter(self.keep_selection)

    def keep_selection(self):
        # Would loop forever while inactive
        if self and self.selected and self.GetTopLevelParent().IsActive():
            self.take_focus()

    def take_focus(self):
        """Gives the keyboard to the editor itself instead of one of its text boxes."""
        # GTK does not let a window that has text boxes in it take the focus
        self.SetCanFocus(True)
        self.SetFocusIgnoringChildren()

    def on_focus_lost(self, event):
        event.Skip()
        event.GetEventObject().show_hint(False)
        self.menu.Hide()
        self.bar.Hide()

    def on_box_click(self, event):
        i = self.rows.index(event.GetEventObject().GetParent())
        if event.ShiftDown() and self.extend_selection(i):
            return
        if self.document.blocks[i].type == "page":
            self.open_link(i)
        elif self.document.blocks[i].type in ATOMIC:
            self.select(i, i)
        else:
            self.clear_selection()
            event.Skip()

    def extend_selection(self, i):
        """Shift+click: selects from the block with the cursor to the clicked one.

        False if it is the same block.
        """
        focused = [n for n, row in enumerate(self.rows) if row.box.HasFocus()]
        start = self.anchor if self.selected else focused[0] if focused else i
        if start == i:
            return False
        self.select(start, i)
        return True

    # --- After a change ---

    def apply(self, place):
        """Refreshes the screen after the Document changed, and puts the cursor in its place."""
        self.selected = None
        self.sync()
        self.focus(*place)
        self.on_change()

    def apply_to(self, first, last, cursor):
        """Like apply, but the blocks stay selected if cursor is None.

        That means the key was pressed with blocks selected.
        """
        if cursor is not None:
            self.apply((first, cursor))
            return
        self.selected = None
        self.sync()
        self.select(first, last)
        self.on_change()

    def go_back(self, action):
        self.menu.Hide()
        self.next_style = None
        self.end_drag()
        if action():
            self.selected = None
            i = self.sync()
            self.focus(i, len(self.document.blocks[i].text))
            self.on_change()

    # --- Page title ---

    def on_title(self, event):
        text = self.title.GetValue()
        # Windows also sends this event when the color or font changes
        if text == self.shown_title:
            return
        if "\n" in text:  # pasted text may have several lines
            text = " ".join(text.split())
            self.title.ChangeValue(text)
            self.title.SetInsertionPointEnd()
        self.title.show_hint(True)
        if self.title.fit_height():
            self.place_rows()
        self.shown_title = text
        if self.pages:
            self.pages.set_title(text)

    def on_title_key(self, event):
        if event.GetKeyCode() in ENTER + (wx.WXK_DOWN, wx.WXK_TAB):
            self.focus(0, 0)
        else:
            event.Skip()

    def on_title_focus(self, event):
        event.Skip()
        self.clear_selection()

    # --- Keyboard ---

    def on_text(self, event):
        row = event.GetEventObject().GetParent()
        i = self.rows.index(row)
        block = self.document.blocks[i]
        text = row.box.GetValue()
        if text == block.text:
            return
        typed = len(text) == len(block.text) + 1
        cursor = row.box.get_selected_range()[0]
        self.document.set_text(i, text, cursor)
        if typed and self.next_style and self.next_style[:2] == (i, cursor - 1):
            self.document.set_letter_style(i, cursor - 1, self.next_style[2])
        self.next_style = None
        row.shown = replace(block)
        row.paint(block, self.theme)
        if row.box.fit_height():
            self.place_rows()
            self.scroll_to_cursor(row.box)

        place = self.document.shortcut(i, cursor) if typed else None
        mark = self.document.inline_mark(i, cursor) if typed and not place else None
        if place or mark:
            self.sync()
            self.focus(*(place or mark))
            if mark:
                self.next_style = (*mark, 0)  # plain text continues after the mark
        elif typed and block.type != "code" and self.open_typed_menu(i, text[:cursor]):
            pass
        elif self.menu.IsShown():
            self.filter_menu(i, text, cursor)
        self.on_change()

    def open_typed_menu(self, i, before):
        """Opens the menu of "/" or "[[" if the text before the cursor ends with it.

        Returns True if it opened one.
        """
        if before.endswith("/") and before[-2:-1] in ("", " "):
            self.open_menu(i, "/", len(before), self.find_commands)
        elif self.pages and before.endswith("[["):
            self.open_menu(i, "[[", len(before), self.find_pages)
        else:
            return False
        return True

    def filter_menu(self, i, text, cursor):
        """Searches in the open menu, or closes it if the cursor left the searched text."""
        start = self.menu_place[1]
        query = start + len(self.menu_prefix)  # where the searched text starts
        if (
            text[start:query] == self.menu_prefix
            and cursor >= query
            and text[query : query + 1] != " "
        ):
            self.menu_place = (i, start, cursor)
            self.menu.filter(text[query:cursor])
        else:
            self.menu.Hide()

    def on_key(self, event):
        """Keys pressed while in a text box."""
        box = event.GetEventObject()
        i = self.rows.index(box.GetParent())
        key = event.GetKeyCode()
        if is_altgr(event):
            event.Skip()
            return
        if self.menu.IsShown() and self.menu_key(key):
            return
        start, end = box.get_selected_range()
        block = self.document.blocks[i]
        length = len(block.text)
        if key == wx.WXK_TAB and block.type == "code" and not event.HasAnyModifiers():
            box.WriteText("    ")
        elif self.block_key(event, i, i, start):
            pass
        elif key in ENTER and event.ShiftDown():
            box.WriteText("\n")  # Windows itself would insert \v instead of \n
        elif key in ENTER:
            self.apply(self.document.split(i, start, end))
        elif key == wx.WXK_BACK and start == end == 0:
            self.apply_if(self.document.merge_up(i))
        elif key == wx.WXK_DELETE and start == end == length:
            self.apply_if(self.document.merge_down(i))
        elif key == wx.WXK_ESCAPE:
            self.select(i, i)
        elif (
            key in STEPS
            and not event.ControlDown()
            and self.on_edge_line(box, 0 if key == wx.WXK_UP else box.GetLastPosition())
        ):
            self.leave_box(i, STEPS[key], event)
        elif not self.text_shortcut(event, i, start, end):
            event.Skip()  # the text box handles the other keys

    def text_shortcut(self, event, i, start, end):
        """Shortcuts for the text of a block: select all, clipboard and styles.

        start, end: the selected text. Returns True if the key is one.
        """
        box = event.GetEventObject()
        block = self.document.blocks[i]
        key = event.GetKeyCode()
        control = event.GetModifiers() == wx.MOD_CONTROL
        shift = event.GetModifiers() == wx.MOD_SHIFT
        # First the text of the block, on the second press all blocks
        if control and key == ord("A"):
            if (start, end) != (0, len(block.text)):
                box.SelectAll()
            else:
                self.select(0, len(self.rows) - 1)
        elif (control and key == ord("V")) or (shift and key == wx.WXK_INSERT):
            self.paste_into_text(i)
        elif (control and key in (ord("C"), ord("X"), wx.WXK_INSERT)) or (
            shift and key == wx.WXK_DELETE
        ):
            if start != end:  # the box copies the text, we keep its styles
                part = block.part(start, end)
                self.copied = (part.text, [Block(text=part.text, styles=part.styles)])
            event.Skip()
        elif self.style_of(event):
            self.change_style(i, start, end, self.style_of(event))
        elif event.ControlDown() and not event.AltDown() and ord("A") <= key <= ord("Z"):
            pass  # the box's own shortcuts (such as Ctrl+R to align right) are not used
        else:
            return False
        return True

    def on_select_key(self, event):
        """Keys pressed while blocks are selected."""
        if not self.selected or is_altgr(event):
            event.Skip()
            return
        if self.dragged:  # if blocks change while dragging, the wrong ones would be moved
            if event.GetKeyCode() == wx.WXK_ESCAPE:
                self.end_drag()
            return
        first, last = self.selected
        key = event.GetKeyCode()
        head = last if first == self.anchor else first  # the moving end of the selection
        if self.block_key(event, first, last, None):
            pass
        elif key in STEPS:
            target = self.document.neighbor(head, STEPS[key])
            if target is not None:
                self.select(self.anchor if event.ShiftDown() else target, target)
        elif key in ENTER and self.document.blocks[head].type == "page":
            self.open_link(head)
        elif key in ENTER and self.document.blocks[head].type == "table":
            self.rows[head].content.focus(0, 0)
        elif key in ENTER or key == wx.WXK_ESCAPE:
            self.focus(head, len(self.document.blocks[head].text))
        elif key in (wx.WXK_BACK, wx.WXK_DELETE):
            self.apply(self.document.delete(first, last))
        elif not self.select_shortcut(event, first, last):
            event.Skip()

    def select_shortcut(self, event, first, last):
        """Shortcuts for selected blocks: select all, clipboard and styles.

        Returns True if the key is one.
        """
        key = event.GetKeyCode()
        control = event.GetModifiers() == wx.MOD_CONTROL
        if self.style_of(event):
            self.document.set_style(
                first, self.document.range_end(first, last) - 1, self.style_of(event)
            )
            self.apply_to(first, last, None)
        elif control and key == ord("A"):
            self.select(0, len(self.rows) - 1)
        elif control and key in (ord("C"), ord("X")):
            self.copy(first, last)
            if key == ord("X"):
                self.apply(self.document.delete(first, last))
        elif control and key == ord("V"):
            text = read_clipboard()
            if not text:
                self.paste_picture(last)
            else:
                self.apply(self.document.insert_after(last, self.to_blocks(text)))
        else:
            return False
        return True

    def block_key(self, event, first, last, cursor):
        """Block commands that work both while typing and with blocks selected.

        Returns True if the key is one.
        """
        key = event.GetKeyCode()
        control, shift, alt = event.ControlDown(), event.ShiftDown(), event.AltDown()
        if control and key == ord("Z"):
            if shift:
                self.redo()
            else:
                self.undo()
        elif control and key == ord("Y"):
            self.redo()
        elif control and shift and 0 < key < 128 and chr(key) in TYPE_KEYS:
            self.document.set_type(first, TYPE_KEYS[chr(key)], last)
            self.apply_to(first, last, cursor)
        elif control and not shift and key == ord("D"):
            first, last = self.document.duplicate(first, last)
            self.apply_to(first, last, cursor)
        elif key in STEPS and (alt or (control and shift)):
            new = self.document.move_step(first, last, STEPS[key])
            self.apply_to(new, new + last - first, cursor)
        elif key == wx.WXK_TAB and not control:
            if self.document.shift(first, last, -1 if shift else 1):
                self.apply_to(first, last, cursor)
        elif control and key in ENTER:
            if self.document.blocks[first].type in ("todo", "toggle"):
                self.document.toggle(first)
                self.apply_to(first, last, cursor)
            else:
                self.apply(self.document.insert_after(last))
        else:
            return False
        return True

    def style_of(self, event):
        """The style if the key is a style shortcut, otherwise None."""
        key = event.GetKeyCode()
        if event.GetModifiers() == wx.MOD_CONTROL and key < 128:
            return STYLE_KEYS.get(chr(key))
        if event.GetModifiers() == wx.MOD_CONTROL | wx.MOD_SHIFT and key == ord("S"):
            return STRIKE
        return None

    def change_style(self, i, start, end, style):
        block = self.document.blocks[i]
        if block.type == "code":
            return
        if start == end:  # without a selection it applies to the next letter typed
            if self.next_style and self.next_style[:2] == (i, start):
                value = self.next_style[2]
            else:
                value = DIGITS.index(fill(block.text, block.styles)[start - 1]) if start else 0
            self.next_style = (i, start, value ^ style)
            return
        self.document.set_style(i, i, style, start, end)
        self.sync()  # the cursor and the selection stay where they are
        self.on_change()

    def apply_if(self, place):
        if place:
            self.apply(place)

    def on_edge_line(self, box, edge):
        """Is the cursor on the same visible line as the position edge?

        Long text wraps onto several lines.
        """
        return box.PositionToCoords(box.GetInsertionPoint()).y == box.PositionToCoords(edge).y

    def leave_box(self, i, step, event):
        """An arrow key on the first/last line of the box: goes to the next block.

        With Shift selects blocks.
        """
        target = self.document.neighbor(i, step)
        if event.ShiftDown():
            self.select(i, i if target is None else target)
            return
        while target is not None and self.document.blocks[target].type in ATOMIC:
            target = self.document.neighbor(target, step)
        if target is None:
            if step == -1 and self.title.IsShown():
                self.title.SetFocus()
            else:
                event.Skip()
            return
        box, target_box = self.rows[i].box, self.rows[target].box
        edge = target_box.GetLastPosition() if step == -1 else 0
        # The cursor keeps its horizontal position
        x = box.PositionToCoords(box.GetInsertionPoint()).x
        _, position = target_box.HitTestPos(wx.Point(x, target_box.PositionToCoords(edge).y))
        target_box.SetFocus()
        target_box.SetInsertionPoint(position)

    # --- Clipboard ---

    def copy(self, first, last):
        blocks = self.document.blocks[first : self.document.range_end(first, last)]
        level = min(block.indent for block in blocks)
        blocks = [replace(block, indent=block.indent - level) for block in blocks]
        text = blocks_to_markdown(blocks)
        self.copied = (text, blocks)
        write_clipboard(text)

    def to_blocks(self, text):
        """The blocks to paste.

        If the text on the clipboard is our own copy, uses the original blocks, which keeps colors
        and toggle lists.
        """
        copied_text, blocks = self.copied
        return blocks if blocks and text == copied_text else from_markdown(text)

    def paste_into_text(self, i):
        text = read_clipboard()
        if not text:
            self.paste_picture(i)
            return
        box = self.rows[i].box
        ours = self.copied[1] and text == self.copied[0]
        if self.document.blocks[i].type == "code" or ("\n" not in text and not ours):
            box.WriteText(text)
            return
        start, end = box.get_selected_range()
        self.apply(self.document.insert_blocks(i, start, self.to_blocks(text), end))

    def paste_picture(self, i):
        """If there is an image on the clipboard, such as a screenshot, adds it as a block."""
        data = read_clipboard_picture() if self.pages else None
        if not data:
            return
        try:
            name = self.pages.images.add(data)
        except ValueError as error:  # too large
            show_error(self, f"Could not add the image: {error}")
            return
        self.apply(self.document.insert_atomic(i, Block("image", image=name)))

    # --- Image and table blocks ---

    def resize_picture(self, row, percent):
        self.document.set_size(self.rows.index(row), percent)
        self.sync()
        self.on_change()

    def type_in_table(self, row, text):
        """Called while typing in a cell; letters typed one after another are one undo step."""
        i = self.rows.index(row)
        self.document.set_text(i, text)
        row.box.ChangeValue(text)
        row.shown = replace(self.document.blocks[i])
        row.content.block = row.shown
        self.on_change()

    def edit_table(self, row, text, header):
        """Adding or removing a row or column."""
        self.document.set_table(self.rows.index(row), text, header)
        self.sync()
        self.on_change()

    def paste_plain(self, box):
        box.WriteText(" ".join(read_clipboard().split()))

    def select_row(self, row):
        self.select(self.rows.index(row), self.rows.index(row))

    def leave_block(self, row, step):
        """Goes to the next block when leaving the top or bottom of the table."""
        i = self.document.neighbor(self.rows.index(row), step)
        if i is not None:
            self.focus(i, 0 if step == 1 else len(self.document.blocks[i].text))
        elif step == 1:
            self.apply(self.document.insert_after(self.rows.index(row)))

    # --- The "/" and "[[" menu ---

    def open_menu(self, i, prefix, cursor, find):
        self.menu_prefix = prefix
        self.menu_place = (i, cursor - len(prefix), cursor)
        self.menu.open_below(self.rows[i].box, find)

    def find_commands(self, query):
        return find_items(query, ITEMS + PAGE_ITEMS if self.pages else ITEMS)

    def find_pages(self, query):
        found = [
            (title or "Untitled", "page", str(page_id))
            for page_id, title in self.pages.page_titles().items()
            if fold(query) in fold(title or "Untitled")
        ]
        return found + [("New page: " + (query or "Untitled"), "new_page", query)]

    def find_headings(self, query):
        return [
            ("    " * (int(block.type[1]) - 1) + block.text, "goto", str(i))
            for i, block in self.document.headings()
            if fold(query) in fold(block.text)
        ]

    def open_link(self, i):
        # This row is deleted when the page changes; let the mouse event end first
        if self.pages:
            wx.CallAfter(self.pages.open_page, self.document.blocks[i].page)

    def open_backlinks(self):
        show_menu(
            self,
            [
                (
                    title.strip() or "Untitled",
                    lambda page_id=page_id: self.pages.open_page(page_id),
                    "page",
                )
                for page_id, title in self.pages.backlinks()
            ],
            self.links.ClientToScreen((0, px(32))),
        )

    def menu_key(self, key):
        """Handles the key and returns True if it belongs to the menu."""
        if key in STEPS:
            self.menu.step(STEPS[key])
        elif key in ENTER or key == wx.WXK_TAB:
            self.menu.pick()
        elif key == wx.WXK_ESCAPE:
            self.menu.Hide()
        else:
            return False
        return True

    def pick_from_menu(self, kind, value):
        i, slash, end = self.menu_place
        text = self.document.blocks[i].text
        # The "/heading" text is deleted
        self.document.set_text(i, text[:slash] + text[end:], slash)
        if kind == "new_page":
            kind, value = "page", str(self.pages.create_page(value))
        if kind in ("page", "insert") or value == "divider":
            new = self.new_atomic(kind, value)
            if new is None:
                self.apply((i, slash))
                return
            place = self.document.insert_atomic(i, new)
            self.apply(place)
            if value == "table":
                self.rows[place[0] - 1].content.focus(0, 0)
            return
        if kind == "goto":
            self.document.reveal(int(value))
            self.apply((int(value), 0))
            return
        if kind in ("link", "outline"):  # these commands open a second menu
            self.apply((i, slash))
            if kind == "outline":
                self.open_menu(i, "", slash, self.find_headings)
            else:
                self.rows[i].box.WriteText("[")
                self.rows[i].box.WriteText("[")
            return
        if kind == "color":
            self.document.set_color(i, i, value)
        else:
            self.document.set_type(i, value)
        self.apply((i, slash))

    def new_atomic(self, kind, value):
        """The block without text that was picked in the menu; None if no picture was chosen."""
        if kind == "page":
            return Block("page", "Untitled", page=int(value))
        if value == "divider":
            return Block("divider")
        if value == "table":
            return Block("table", NEW)
        picked = pick_image(self, self.pages.images) if self.pages else None
        return Block("image", image=picked) if picked is not None else None

    # --- Format bar ---

    def update_bar(self, row):
        """Shows the bar above the selected text in the box, if there is any."""
        if not self or row not in self.rows:  # the row may have been deleted in the meantime
            return
        block = self.document.blocks[self.rows.index(row)]
        start, end = row.box.get_selected_range()
        if start == end or not row.box.HasFocus() or block.type in ("code", *ATOMIC):
            self.bar.Hide()
        else:
            self.bar.show_above(row, block, start, end)

    def bar_place(self):
        """The (block, start, end) of the selection the bar is showing."""
        return self.rows.index(self.bar.row), self.bar.start, self.bar.end

    def bar_style(self, style):
        i, start, end = self.bar_place()
        self.change_style(i, start, end, style)
        self.update_bar(self.rows[i])

    def bar_types(self, point):
        i, start, end = self.bar_place()

        def set_type(block_type):
            self.document.set_type(i, block_type)
            self.apply((i, end))

        show_menu(self, type_items(self.document.blocks[i].type, set_type), point)

    def bar_colors(self, point):
        i, start, end = self.bar_place()

        def set_color(color):
            self.document.set_text_color(i, start, end, color)
            self.sync()
            self.on_change()

        show_menu(
            self,
            color_items(letter_color(self.document.blocks[i].styles, start), set_color),
            point,
        )

    # --- Mouse ---

    def on_plus(self, event):
        """Opens an empty block below and shows the "/" menu.

        Uses the block itself if it is empty.
        """
        i = self.rows.index(event.GetEventObject().GetParent())
        block = self.document.blocks[i]
        place = (
            (i, 0) if block.type == "text" and not block.text else self.document.insert_after(i)
        )
        self.apply(place)
        self.rows[place[0]].box.WriteText("/")

    def on_marker_click(self, event):
        i = self.rows.index(event.GetEventObject().GetParent())
        if self.document.blocks[i].type in ("todo", "toggle"):
            self.document.toggle(i)
            self.apply((i, len(self.document.blocks[i].text)))
        elif self.document.blocks[i].type == "callout":
            block, marker = self.document.blocks[i], event.GetEventObject()

            def change(icon):
                # It may have been deleted while the window was open
                if self.document.blocks[i : i + 1] == [block]:
                    self.document.set_icon(i, icon)
                    self.apply((i, len(block.text)))

            pick_emoji(self, change, marker.ClientToScreen((0, marker.GetSize().height)))

    def on_link(self, event):
        if event.GetMouseEvent().LeftUp():
            link = event.GetEventObject().GetRange(event.GetURLStart(), event.GetURLEnd())
            if link.startswith("www."):
                link = "https://" + link
            # Links such as file: could run a program
            if link.startswith(("http://", "https://")):
                wx.LaunchDefaultBrowser(link)

    def on_empty_click(self, event):
        """Clicking the space below the blocks goes to the last block.

        The space at the sides does nothing.
        """
        if self.rows and event.GetPosition().y > self.page_bottom():
            i = len(self.rows) - 1
            self.focus(i, len(self.document.blocks[i].text))

    def on_drag_start(self, event):
        i = self.rows.index(event.GetEventObject().GetParent())
        if event.ShiftDown() and self.extend_selection(i):
            return
        if not self.selected or not self.selected[0] <= i <= self.selected[1]:
            self.select(i, i)
        self.dragged = self.selected
        self.drag_y = self.ScreenToClient(
            event.GetEventObject().ClientToScreen(event.GetPosition())
        ).y
        self.CaptureMouse()  # events keep coming even when the mouse leaves the editor

    def on_drag(self, event):
        if not self.dragged:
            return
        y = event.GetPosition().y
        # A shaking hand while clicking does not count as dragging
        if not self.drop_line.IsShown() and abs(y - self.drag_y) < 4:
            return
        # The page scrolls at the edges
        if y < px(20) or y > self.GetClientSize().height - px(20):
            self.Scroll(-1, self.GetViewStart()[1] + (-1 if y < px(20) else 1))
        gap = self.gap_at(y)
        if gap < len(self.rows):
            line_y = self.rows[gap].GetPosition().y - 2
        else:
            line_y = self.page_bottom()
        self.drop_line.SetSize(
            self.rows[0].GetPosition().x + HANDLES_WIDTH,
            line_y,
            self.rows[0].GetSize().width - HANDLES_WIDTH,
            3,
        )
        self.drop_line.Show()
        self.drop_line.Raise()

    def page_bottom(self):
        return max(row.GetRect().GetBottom() for row in self.rows if row.IsShown())

    def gap_at(self, y):
        """The position of the row that the dropped block goes in front of."""
        for i, row in enumerate(self.rows):
            if row.IsShown() and row.GetPosition().y + row.GetSize().height / 2 > y:
                return i
        return len(self.rows)

    def on_drop(self, event):
        if not self.dragged:
            return
        first, last = self.dragged
        gap = self.gap_at(event.GetPosition().y)
        clicked = not self.drop_line.IsShown()
        self.end_drag()
        if clicked:
            show_menu(self, self.block_menu(first, last), search=True)
            return
        new = self.document.move_to(first, last, gap)
        if new != first:
            self.apply_to(new, new + last - first, None)

    def end_drag(self):
        self.dragged = None
        self.drop_line.Hide()
        if self.HasCapture():
            self.ReleaseMouse()

    def block_menu(self, first, last):
        def set_type(block_type):
            self.document.set_type(first, block_type, last)
            self.apply_to(first, last, None)

        def set_color(color):
            self.document.set_color(first, self.document.range_end(first, last) - 1, color)
            self.apply_to(first, last, None)

        block = self.document.blocks[first]
        return block_items(
            block.type,
            block.color,
            self.document.count(first, last),
            set_type,
            set_color,
            lambda: self.apply_to(*self.document.duplicate(first, last), None),
            lambda: self.apply(self.document.delete(first, last)),
        )


def read_clipboard():
    data = wx.TextDataObject()
    if wx.TheClipboard.Open():
        wx.TheClipboard.GetData(data)
        wx.TheClipboard.Close()
    return data.GetText().replace("\r\n", "\n")


def read_clipboard_picture():
    """The image on the clipboard as PNG data; None if there is none."""
    data = wx.BitmapDataObject()
    if not wx.TheClipboard.Open():
        return None
    found = wx.TheClipboard.IsSupported(wx.DataFormat(wx.DF_BITMAP)) and wx.TheClipboard.GetData(
        data
    )
    wx.TheClipboard.Close()
    stream = io.BytesIO()
    return (
        stream.getvalue()
        if found and data.GetBitmap().ConvertToImage().SaveFile(stream, wx.BITMAP_TYPE_PNG)
        else None
    )


def write_clipboard(text):
    if wx.TheClipboard.Open():
        wx.TheClipboard.SetData(wx.TextDataObject(text))
        wx.TheClipboard.Close()


def sample_blocks():
    return [
        Block("h1", "Python project"),
        Block("text", "This page is for trying the editor by itself. Type / on an empty line."),
        Block("callout", "Esc selects the block, Tab indents it."),
        Block(
            "text",
            "Bold, italic, code. https://python.org",
            styles="1111" + "00" + "222222" + "00" + "gggg" + "0" * 20,
        ),
        Block("h2", "Tasks"),
        Block("todo", "Decide the scope", True),
        Block("todo", "Finish the editor"),
        Block("todo", "Write the tests", indent=1),
        Block("toggle", "Toggle list"),
        Block("bullet", "First item", indent=1),
        Block("bullet", "Second item", indent=1),
        Block("number", "This first"),
        Block("number", "Then this", color="red"),
        Block("divider"),
        Block("quote", "Less code, fewer bugs.", color="blue_back"),
        Block("code", "def add(a, b):\n    return a + b"),
        Block(),
    ]


if __name__ == "__main__":
    # py -m ui.editor       sample page
    # py -m ui.editor 200   page with 200 blocks
    blocks = (
        [Block("text", f"Block {n + 1}") for n in range(int(sys.argv[1]))]
        if len(sys.argv) > 1
        else sample_blocks()
    )
    app = wx.App()
    frame = wx.Frame(None, title="Editor", size=(800, 800))
    editor = Editor(frame, on_change=lambda: None)
    editor.show(Document(blocks))
    editor.focus(len(blocks) - 1, 0)
    frame.Show()
    app.MainLoop()
