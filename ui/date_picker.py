"""The date picker: type the date or click it in the month."""

from calendar import Calendar
from datetime import date, timedelta

import wx

from core.database import MONTHS, Property, parse_value, show_value
from ui.calendar_view import DAYS, other_month
from ui.popup import Popup
from ui.theme import GAP, px
from ui.theme import THEME as theme
from ui.widgets import draw_round, draw_text, ui_font

CELL = px(32)
STEPS = {wx.WXK_UP: -7, wx.WXK_DOWN: 7}
DATE = Property(0, "", "date")


class Month(wx.Panel):
    """The days of the month; the selected day is blue."""

    def __init__(self, parent, day, on_pick):
        super().__init__(parent, size=(7 * CELL, 7 * CELL))
        self.day, self.on_pick = day, on_pick
        self.hovered = None
        self.SetBackgroundStyle(wx.BG_STYLE_PAINT)
        self.Bind(wx.EVT_PAINT, self.on_paint)
        self.Bind(wx.EVT_MOTION, lambda event: self.set_hovered(self.at(event.GetPosition())))
        self.Bind(wx.EVT_LEAVE_WINDOW, lambda event: self.set_hovered(None))
        self.Bind(wx.EVT_LEFT_UP, self.on_click)

    def weeks(self):
        return Calendar().monthdatescalendar(self.day.year, self.day.month)

    def at(self, point):
        # The first row has the names of the days
        week, day = point.y // CELL - 1, point.x // CELL
        weeks = self.weeks()
        return weeks[week][day] if 0 <= week < len(weeks) and 0 <= day < 7 else None

    def set_day(self, day):
        self.day = day
        self.Refresh()

    def set_hovered(self, day):
        if day != self.hovered:
            self.hovered = day
            self.Refresh()

    def on_click(self, event):
        day = self.at(event.GetPosition())
        if day:
            self.on_pick(day)

    def on_paint(self, event):
        dc = wx.AutoBufferedPaintDC(self)
        dc.SetBackground(wx.Brush(theme["popup"]))
        dc.Clear()
        dc.SetFont(ui_font(9))
        dc.SetTextForeground(theme["faint"])
        for d, name in enumerate(DAYS):
            draw_text(dc, name, wx.Rect(d * CELL, 0, CELL, CELL), wx.ALIGN_CENTRE_HORIZONTAL)
        for w, week in enumerate(self.weeks(), 1):
            for d, day in enumerate(week):
                cell = wx.Rect(d * CELL + 1, w * CELL + 1, CELL - 2, CELL - 2)
                if day == self.day or day == self.hovered:
                    draw_round(dc, cell, px(5), theme["accent" if day == self.day else "hover"])
                dc.SetFont(ui_font(9.5, 700 if day == date.today() else 400))
                dc.SetTextForeground(
                    wx.WHITE
                    if day == self.day
                    else theme["text" if day.month == self.day.month else "faint"]
                )
                dc.DrawLabel(str(day.day), cell, wx.ALIGN_CENTRE)


class DatePicker(Popup):
    def __init__(self, parent, stored, on_pick):
        """stored: the stored date or "". on_pick(text to store); "Clear" sends an empty text."""
        super().__init__(parent, "31.12.2026")
        self.on_pick = on_pick
        self.box.SetValue(show_value(DATE, stored))
        self.name = wx.StaticText(self.body)
        self.name.SetFont(ui_font(weight=600))
        self.name.SetForegroundColour(theme["text"])
        self.month = Month(
            self.body,
            date.fromisoformat(stored) if stored else date.today(),
            lambda day: self.pick(day.isoformat()),
        )
        months = wx.BoxSizer(wx.HORIZONTAL)
        months.Add(self.name, 1, wx.ALIGN_CENTRE_VERTICAL | wx.LEFT, px(8))
        months.Add(self.button("", lambda: self.step_month(-1), "left"))
        months.Add(self.button("", lambda: self.step_month(1), "right"))
        buttons = wx.BoxSizer(wx.HORIZONTAL)
        buttons.Add(self.button("Today", lambda: self.pick(date.today().isoformat())))
        buttons.Add(self.button("Clear", lambda: self.pick("")))
        sizer = wx.BoxSizer(wx.VERTICAL)
        sizer.Add(self.box, 0, wx.EXPAND | wx.ALL, GAP + px(4))
        sizer.Add(months, 0, wx.EXPAND | wx.LEFT | wx.RIGHT, GAP)
        sizer.Add(self.month, 0, wx.LEFT | wx.RIGHT, GAP)
        sizer.Add(buttons, 0, wx.ALL, GAP)
        self.body.SetSizer(sizer)
        self.show_name()
        self.finish(self.body.GetBestSize() + wx.Size(2, 2))
        self.box.SelectAll()
        self.box.Bind(wx.EVT_TEXT, self.on_text)

    def show_name(self):
        self.name.SetLabel(f"{MONTHS[self.month.day.month - 1]} {self.month.day.year}")
        self.body.Layout()

    def go(self, day):
        self.month.set_day(day)
        self.show_name()

    def step_month(self, amount):
        self.go(other_month(self.month.day, amount))

    def written(self):
        """The date in the box; None if it is incomplete or wrong."""
        try:
            return parse_value(DATE, self.box.GetValue())
        except ValueError:
            return None

    def on_text(self, event):
        if self.written():
            self.go(date.fromisoformat(self.written()))

    def on_key(self, key):
        if key in STEPS:
            day = self.month.day + timedelta(STEPS[key])
            self.box.ChangeValue(show_value(DATE, day.isoformat()))
            self.go(day)
        elif key in (wx.WXK_RETURN, wx.WXK_NUMPAD_ENTER) and wx.Window.FindFocus() == self.box:
            if self.written() is not None:  # if it is wrong, the window stays open
                self.pick(self.written())
        else:
            return False
        return True

    def pick(self, stored):
        self.close()
        wx.CallAfter(self.on_pick, stored)


def pick_date(window, stored, on_pick, point):
    DatePicker(window.GetTopLevelParent(), stored, on_pick).open(point)
