"""The calendar view of a database: each day holds the pages with that date.

Dragging one changes its date.
"""

from datetime import date

import wx

from core.database import MONTHS
from ui.theme import THEME, px
from ui.widgets import FlatButton, draw_icon, draw_round, draw_text, ui_font

DAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
TOP, NAMES = px(40), px(26)  # the rows with the month and the names of the days
CARD = px(26)
DRAG_START = 5


def other_month(day, amount):
    """The first day of the month that is amount months later (or earlier, if negative)."""
    months = day.year * 12 + day.month - 1 + amount
    return date(months // 12, months % 12 + 1, 1)


class CalendarView(wx.Panel):
    def __init__(self, parent, on_open, on_new, on_move, on_menu):
        """on_open(row), on_new(day), on_move(row, day), on_menu(row). Days are date objects."""
        super().__init__(parent, style=wx.FULL_REPAINT_ON_RESIZE)
        self.on_open, self.on_new, self.on_move, self.on_menu = on_open, on_new, on_move, on_menu
        self.theme = THEME
        self.month = date.today().replace(day=1)
        self.find = None  # find(year, month) -> weeks
        self.icons = {}
        self.weeks = []
        self.hovered = None  # the (week, day) under the mouse
        self.pressed = None  # the pressed (row, point)
        self.dragging = False
        self.SetBackgroundStyle(wx.BG_STYLE_PAINT)
        self.previous = self.button("", "left", lambda: self.step(-1))
        self.today = self.button("Today", "", lambda: self.go(date.today()))
        self.next = self.button("", "right", lambda: self.step(1))
        self.Bind(wx.EVT_SIZE, self.on_size)
        self.Bind(wx.EVT_PAINT, self.on_paint)
        self.Bind(wx.EVT_MOTION, self.on_motion)
        self.Bind(wx.EVT_LEAVE_WINDOW, lambda event: self.set_hovered(None))
        self.Bind(wx.EVT_LEFT_DOWN, self.on_press)
        self.Bind(wx.EVT_LEFT_UP, self.on_release)
        self.Bind(wx.EVT_RIGHT_UP, self.on_right_click)
        self.Bind(wx.EVT_MOUSE_CAPTURE_LOST, lambda event: self.end_drag())

    def button(self, label, icon, action):
        button = FlatButton(self, label, icon)
        button.Bind(wx.EVT_BUTTON, lambda event: action())
        return button

    def set_theme(self, theme):
        self.theme = theme
        for button in (self.previous, self.today, self.next):
            button.set_theme(theme)
        self.Refresh()

    def fill(self, find, icons):
        self.find, self.icons = find, icons
        self.weeks = find(self.month.year, self.month.month)
        self.Refresh()

    def go(self, day):
        self.month = day.replace(day=1)
        self.fill(self.find, self.icons)

    def step(self, amount):
        self.go(other_month(self.month, amount))

    # --- Places ---

    def on_size(self, event):
        event.Skip()
        x = self.GetClientSize().width
        for button in (self.next, self.today, self.previous):
            x -= button.GetSize().width
            button.SetPosition((x, px(6)))

    def cell(self, week, day):
        width, height = self.GetClientSize()
        height = max(height - TOP - NAMES, px(60)) - 1
        left, right = day * (width - 1) // 7, (day + 1) * (width - 1) // 7
        top, bottom = week * height // len(self.weeks), (week + 1) * height // len(self.weeks)
        return wx.Rect(left, TOP + NAMES + top, right - left, bottom - top)

    def cards(self, week, day):
        """The (place, row) pairs that fit in the day.

        If some do not fit, the last place has their number instead of a row.
        """
        cell, rows = self.cell(week, day), self.weeks[week][day][1]
        room = max((cell.height - px(32)) // CARD, 1)
        shown = rows if len(rows) <= room else [*rows[: room - 1], len(rows) - room + 1]
        return [
            (
                wx.Rect(cell.x + px(5), cell.y + px(30) + n * CARD, cell.width - px(9), CARD - 3),
                row,
            )
            for n, row in enumerate(shown)
        ]

    def add_box(self, week, day):
        """The "+" at the top left while the mouse is over the day."""
        cell = self.cell(week, day)
        return wx.Rect(cell.x + px(5), cell.y + px(4), px(24), px(22))

    def day_at(self, point):
        return next(
            (
                (w, d)
                for w in range(len(self.weeks))
                for d in range(7)
                if self.cell(w, d).Contains(point)
            ),
            None,
        )

    def row_at(self, point):
        place = self.day_at(point)
        found = [row for box, row in self.cards(*place) if box.Contains(point)] if place else []
        return found[0] if found and not isinstance(found[0], int) else None

    # --- Mouse ---

    def set_hovered(self, place):
        if place != self.hovered:
            self.hovered = place
            self.Refresh()

    def on_motion(self, event):
        point = event.GetPosition()
        self.set_hovered(self.day_at(point))
        if self.pressed and event.LeftIsDown() and not self.dragging:
            start = self.pressed[1]
            self.dragging = max(abs(point.x - start.x), abs(point.y - start.y)) >= DRAG_START
            if self.dragging:
                self.CaptureMouse()  # so that the release also arrives outside the window
        self.SetCursor(
            wx.Cursor(wx.CURSOR_HAND if self.dragging or self.row_at(point) else wx.CURSOR_ARROW)
        )

    def on_press(self, event):
        point = event.GetPosition()
        row, place = self.row_at(point), self.day_at(point)
        if row:
            self.pressed = (row, point)
        elif place and self.add_box(*place).Contains(point):
            self.on_new(self.weeks[place[0]][place[1]][0])

    def on_release(self, event):
        pressed, dragging = self.pressed, self.dragging
        self.end_drag()
        place = self.day_at(event.GetPosition())
        if pressed and dragging and place:
            self.on_move(pressed[0], self.weeks[place[0]][place[1]][0])
        elif pressed and not dragging:
            self.on_open(pressed[0])

    def end_drag(self):
        self.pressed, self.dragging = None, False
        if self.HasCapture():
            self.ReleaseMouse()
        self.Refresh()

    def on_right_click(self, event):
        row = self.row_at(event.GetPosition())
        if row:
            self.on_menu(row)

    # --- Drawing ---

    def on_paint(self, event):
        theme = self.theme
        dc = wx.AutoBufferedPaintDC(self)
        dc.SetBackground(wx.Brush(theme["back"]))
        dc.Clear()
        width = self.GetClientSize().width
        dc.SetFont(ui_font(12, 600))
        dc.SetTextForeground(theme["text"])
        draw_text(
            dc, f"{MONTHS[self.month.month - 1]} {self.month.year}", wx.Rect(2, 0, width // 2, TOP)
        )
        dc.SetFont(ui_font(9))
        dc.SetTextForeground(theme["faint"])
        for d, name in enumerate(DAYS):
            draw_text(
                dc,
                name,
                wx.Rect(d * width // 7, TOP, width // 7, NAMES),
                wx.ALIGN_CENTRE_HORIZONTAL,
            )
        for w, week in enumerate(self.weeks):
            for d, (day, rows) in enumerate(week):
                self.draw_day(dc, w, d, day)

    def draw_day(self, dc, w, d, day):
        theme, cell = self.theme, self.cell(w, d)
        target = self.dragging and self.hovered == (w, d)
        dc.SetPen(wx.Pen(theme["line"]))
        # The weekend is darker
        dc.SetBrush(
            wx.Brush(theme["drop"] if target else theme["code"] if d > 4 else theme["back"])
        )
        dc.DrawRectangle(cell.x, cell.y, cell.width + 1, cell.height + 1)
        number = wx.Rect(cell.x + cell.width - px(28), cell.y + px(4), px(23), px(22))
        today = day == date.today()
        if today:
            draw_round(dc, number, px(11), theme["red"])
        dc.SetFont(ui_font(9.5))
        dc.SetTextForeground(
            wx.WHITE if today else theme["text" if day.month == self.month.month else "faint"]
        )
        dc.DrawLabel(str(day.day), number, wx.ALIGN_CENTRE)
        if self.hovered == (w, d) and not self.dragging:
            draw_icon(dc, "add", self.add_box(w, d), theme["faint"], 9)
        for box, row in self.cards(w, d):
            dc.SetFont(ui_font(9, 500))
            if isinstance(row, int):
                dc.SetTextForeground(theme["faint"])
                draw_text(
                    dc,
                    f"{row} more pages",
                    wx.Rect(box.x + px(4), box.y, box.width - px(4), box.height),
                )
                continue
            draw_round(dc, box, px(4), theme["popup"], theme["line"])
            icon = self.icons.get(row.id)
            if icon:
                draw_icon(
                    dc, icon, wx.Rect(box.x + px(4), box.y, px(18), box.height), theme["text"], 9
                )
                dc.SetFont(ui_font(9, 500))
            dc.SetTextForeground(theme["text"])
            left = px(24) if icon else px(7)
            draw_text(
                dc,
                row.title or "Untitled",
                wx.Rect(box.x + left, box.y, box.width - left - px(4), box.height),
            )
