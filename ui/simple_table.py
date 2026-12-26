"""The simple table block: each cell is a separate text box, and we draw the lines."""

import wx

from core.table import cells, insert_column, insert_row, remove_column, remove_row, set_cell
from ui.menu import show_menu
from ui.text_box import TextBox, is_altgr
from ui.theme import px

PAD_X, PAD_Y = px(9), px(7)


class SimpleTable(wx.Panel):
    def __init__(self, row):
        """row: the BlockRow that holds the table; the parent of that is the editor."""
        super().__init__(row, style=wx.FULL_REPAINT_ON_RESIZE)
        self.row, self.editor = row, row.GetParent()
        self.cells = []  # the text boxes, row by row
        self.xs, self.ys = [0], [0]  # places of the lines
        self.block = None
        self.shown = None  # what the cells show; not repainted unless it changed
        self.SetBackgroundStyle(wx.BG_STYLE_PAINT)
        self.Bind(wx.EVT_PAINT, self.on_paint)

    # --- Showing ---

    def show(self, block, theme, back, font):
        texts = cells(block.text)
        if [len(row) for row in texts] != [len(row) for row in self.cells]:
            for box in self.boxes():
                box.Hide()
                wx.CallAfter(box.Destroy)  # the box may be inside its own key event right now
            self.cells = [[self.make_box() for text in row] for row in texts]
        self.block, self.theme = block, theme
        shown = (block.text, block.header, theme["back"], back, font)
        if shown == self.shown:
            return
        self.shown = shown
        self.SetBackgroundColour(back)
        for r, row in enumerate(texts):
            for c, text in enumerate(row):
                box, heading = self.cells[r][c], block.header and r == 0
                if box.GetValue() != text:
                    box.ChangeValue(text)
                box.SetFont(wx.Font(font).Bold() if heading else font)
                box.SetBackgroundColour(theme["code"] if heading else back)
                # SetFont turns the letters black, and setting the same color again is ignored
                box.SetForegroundColour(wx.NullColour)
                box.SetForegroundColour(theme["text"])
                box.paint("", theme)
        self.Refresh()

    def boxes(self):
        return [box for row in self.cells for box in row]

    def make_box(self):
        box = TextBox(self)
        box.SetEditable(not self.editor.readonly)
        if not self.editor.readonly:
            box.Bind(wx.EVT_TEXT, self.on_text)
            box.Bind(wx.EVT_KEY_DOWN, self.on_key)
            box.Bind(wx.EVT_CONTEXT_MENU, self.on_menu)
            box.Bind(wx.EVT_TEXT_PASTE, lambda event: self.editor.paste_plain(box))
            box.Bind(wx.EVT_SET_FOCUS, lambda event: (event.Skip(), self.editor.clear_selection()))
        return box

    def fit_height(self):
        """Divides the columns equally and fits each row to its tallest cell.

        Returns True if the height changed.
        """
        width, columns = self.row.content_width(), len(self.cells[0])
        self.xs = [round(c * (width - 1) / columns) for c in range(columns + 1)]
        self.ys = [0]
        for row in self.cells:
            for c, box in enumerate(row):
                box.SetSize(
                    self.xs[c] + PAD_X,
                    self.ys[-1] + PAD_Y,
                    max(self.xs[c + 1] - self.xs[c] - 2 * PAD_X, px(10)),
                    -1,
                )
                box.fit_height()
            height = max(box.GetMinSize().height for box in row)
            for box in row:
                box.SetSize(box.GetSize().width, height)
            self.ys.append(self.ys[-1] + height + 2 * PAD_Y)
        changed = self.GetMinSize().height != self.ys[-1] + 1
        self.SetMinSize((-1, self.ys[-1] + 1))
        return changed

    def on_paint(self, event):
        dc = wx.AutoBufferedPaintDC(self)
        dc.SetBackground(wx.Brush(self.GetBackgroundColour()))
        dc.Clear()
        dc.SetPen(wx.Pen(self.theme["line"]))
        if self.block.header:
            dc.SetBrush(wx.Brush(self.theme["code"]))
            dc.DrawRectangle(0, 0, self.xs[-1] + 1, self.ys[1] + 1)
        for x in self.xs:
            dc.DrawLine(x, 0, x, self.ys[-1] + 1)
        for y in self.ys:
            dc.DrawLine(0, y, self.xs[-1] + 1, y)

    # --- Typing ---

    def place_of(self, box):
        return next((r, row.index(box)) for r, row in enumerate(self.cells) if box in row)

    def on_text(self, event):
        box = event.GetEventObject()
        r, c = self.place_of(box)
        # Windows also sends this event when the color changes
        if box.GetValue() != cells(self.block.text)[r][c]:
            self.editor.type_in_table(self.row, set_cell(self.block.text, r, c, box.GetValue()))
            if self.fit_height():
                self.editor.place_rows()

    def focus(self, r, c):
        box = self.cells[r][c]
        box.SetFocus()
        box.SetInsertionPointEnd()
        self.editor.scroll_to_cursor(box)

    def on_key(self, event):
        key, box = event.GetKeyCode(), event.GetEventObject()
        r, c = self.place_of(box)
        control, last_row, last_column = (
            event.ControlDown(),
            len(self.cells) - 1,
            len(self.cells[0]) - 1,
        )
        if is_altgr(event):
            event.Skip()
        elif key == wx.WXK_TAB and not control:
            n = r * (last_column + 1) + c + (-1 if event.ShiftDown() else 1)
            if n == len(self.boxes()):  # Tab in the last cell opens a new row
                self.change(insert_row(self.block.text, last_row + 1), last_row + 1, 0)
            elif n >= 0:
                self.focus(*divmod(n, last_column + 1))
        elif key in (wx.WXK_RETURN, wx.WXK_NUMPAD_ENTER, wx.WXK_DOWN) and self.on_last_line(box):
            if r < last_row:
                self.focus(r + 1, c)
            else:
                self.editor.leave_block(self.row, 1)
        elif key in (wx.WXK_RETURN, wx.WXK_NUMPAD_ENTER):
            pass  # a cell cannot have a second line
        elif (
            key == wx.WXK_UP
            and box.PositionToCoords(box.GetInsertionPoint()).y == box.PositionToCoords(0).y
        ):
            if r:
                self.focus(r - 1, c)
            else:
                self.editor.leave_block(self.row, -1)
        elif key == wx.WXK_ESCAPE:
            self.editor.select_row(self.row)
        elif control and key in (ord("Z"), ord("Y")):
            self.editor.redo() if key == ord("Y") or event.ShiftDown() else self.editor.undo()
        elif control and key == ord("V") or event.ShiftDown() and key == wx.WXK_INSERT:
            self.editor.paste_plain(box)
        elif control and ord("A") <= key <= ord("Z") and key not in (ord("A"), ord("C"), ord("X")):
            pass  # the box's own style shortcuts (such as Ctrl+B) are not saved in a table
        else:
            event.Skip()

    def on_last_line(self, box):
        return (
            box.PositionToCoords(box.GetInsertionPoint()).y
            == box.PositionToCoords(box.GetLastPosition()).y
        )

    # --- Rows and columns ---

    def change(self, text, r, c):
        """Changes the table and puts the cursor in the cell."""
        self.editor.edit_table(self.row, text, self.block.header)
        self.focus(min(r, len(self.cells) - 1), min(c, len(self.cells[0]) - 1))

    def on_menu(self, event):
        show_menu(self, self.menu_items(*self.place_of(event.GetEventObject())))

    def menu_items(self, r, c):
        text = self.block.text
        return [
            ("Insert row above", lambda: self.change(insert_row(text, r), r, c), "add"),
            ("Insert row below", lambda: self.change(insert_row(text, r + 1), r + 1, c), "add"),
            ("Insert column left", lambda: self.change(insert_column(text, c), r, c), "add"),
            (
                "Insert column right",
                lambda: self.change(insert_column(text, c + 1), r, c + 1),
                "add",
            ),
            None,
            (
                "Header row\t" + ("on" if self.block.header else "off"),
                lambda: self.editor.edit_table(self.row, self.block.text, not self.block.header),
                "table",
            ),
            None,
            ("Delete row", lambda: self.change(remove_row(text, r), r, c), "trash"),
            ("Delete column", lambda: self.change(remove_column(text, c), r, c), "trash"),
        ]
