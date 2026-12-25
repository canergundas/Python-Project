import wx

from core.store import StoreError


COLUMNS = ("Yapılacak", "Sürüyor", "Bitti")
DRAG_THRESHOLD = 6


def _label(title):
    return title.strip() or "Adsız"


class _Card(wx.Panel):
    def __init__(self, parent, page_id, title, on_click, on_drag_move, on_drag_end):
        super().__init__(parent, style=wx.BORDER_SIMPLE)
        self.page_id = page_id
        self.title = _label(title)
        self.on_click = on_click
        self.on_drag_move = on_drag_move
        self.on_drag_end = on_drag_end
        self._press_pos = None
        self._dragging = False

        self.SetMinSize((-1, 40))
        self.SetBackgroundColour(wx.SystemSettings.GetColour(wx.SYS_COLOUR_WINDOW))
        self.SetCursor(wx.Cursor(wx.CURSOR_HAND))

        self.Bind(wx.EVT_PAINT, self._on_paint)
        self.Bind(wx.EVT_LEFT_DOWN, self._on_left_down)
        self.Bind(wx.EVT_MOTION, self._on_motion)
        self.Bind(wx.EVT_LEFT_UP, self._on_left_up)
        self.Bind(wx.EVT_MOUSE_CAPTURE_LOST, self._on_capture_lost)

    def _on_paint(self, event):
        dc = wx.PaintDC(self)
        dc.SetFont(self.GetFont())
        dc.SetTextForeground(wx.SystemSettings.GetColour(wx.SYS_COLOUR_WINDOWTEXT))
        rect = self.GetClientRect().Deflate(10, 0)
        dc.DrawLabel(self.title, rect, wx.ALIGN_CENTER_VERTICAL)

    def _on_left_down(self, event):
        self._press_pos = self.ClientToScreen(event.GetPosition())
        self._dragging = False
        if not self.HasCapture():
            self.CaptureMouse()

    def _on_motion(self, event):
        if self._press_pos is None:
            return
        pos = self.ClientToScreen(event.GetPosition())
        if not self._dragging:
            dx = abs(pos.x - self._press_pos.x)
            dy = abs(pos.y - self._press_pos.y)
            if dx < DRAG_THRESHOLD and dy < DRAG_THRESHOLD:
                return
            self._dragging = True
            self.SetCursor(wx.Cursor(wx.CURSOR_SIZING))
        self.on_drag_move(pos)

    def _on_left_up(self, event):
        had_press = self._press_pos is not None
        was_dragging = self._dragging
        self._press_pos = None
        self._dragging = False
        self.SetCursor(wx.Cursor(wx.CURSOR_HAND))
        if self.HasCapture():
            self.ReleaseMouse()
        if not had_press:
            return
        if was_dragging:
            pos = self.ClientToScreen(event.GetPosition())
            self.on_drag_end(self.page_id, pos)
        else:
            self.on_click(self.page_id)

    def _on_capture_lost(self, event):
        self._press_pos = None
        self._dragging = False
        self.SetCursor(wx.Cursor(wx.CURSOR_HAND))
        self.on_drag_move(wx.Point(-9999, -9999))


class _Column(wx.Panel):
    def __init__(self, parent, status, on_add, on_click, on_drag_move, on_drag_end):
        super().__init__(parent, style=wx.BORDER_SIMPLE)
        self.status = status
        self.on_click = on_click
        self.on_drag_move = on_drag_move
        self.on_drag_end = on_drag_end
        self._highlighted = False

        self.header = wx.StaticText(self, label=status)
        font = self.header.GetFont()
        font.MakeBold()
        self.header.SetFont(font)

        self.cards_area = wx.ScrolledWindow(self)
        self.cards_area.SetScrollRate(0, 10)
        self.cards_sizer = wx.BoxSizer(wx.VERTICAL)
        self.cards_area.SetSizer(self.cards_sizer)

        btn_add = wx.Button(self, label="+ Kart ekle")
        btn_add.Bind(wx.EVT_BUTTON, lambda e: on_add(self.status))

        sizer = wx.BoxSizer(wx.VERTICAL)
        sizer.Add(self.header, 0, wx.EXPAND | wx.ALL, 8)
        sizer.Add(wx.StaticLine(self), 0, wx.EXPAND)
        sizer.Add(self.cards_area, 1, wx.EXPAND | wx.ALL, 6)
        sizer.Add(btn_add, 0, wx.EXPAND | wx.ALL, 6)
        self.SetSizer(sizer)

    def set_highlight(self, active):
        if self._highlighted == active:
            return
        self._highlighted = active
        self.header.SetLabel(f"» {self.status}" if active else self.status)
        if active:
            self.cards_area.SetBackgroundColour(wx.Colour(220, 235, 255))
        else:
            self.cards_area.SetBackgroundColour(wx.NullColour)
        self.cards_area.Refresh()
        self.Refresh()

    def set_cards(self, cards):
        self.cards_area.DestroyChildren()
        for page_id, title in cards:
            card = _Card(
                self.cards_area,
                page_id,
                title,
                self.on_click,
                self.on_drag_move,
                self.on_drag_end,
            )
            self.cards_sizer.Add(card, 0, wx.EXPAND | wx.BOTTOM, 6)
        self.cards_area.FitInside()
        self.cards_area.Layout()


class Board(wx.Panel):
    def __init__(self, parent, store, on_open_card, on_pages_changed):
        super().__init__(parent)
        self.store = store
        self.on_open_card = on_open_card
        self.on_pages_changed = on_pages_changed
        self.page_id = None

        self.columns = {}
        sizer = wx.BoxSizer(wx.HORIZONTAL)
        for status in COLUMNS:
            col = _Column(
                self,
                status,
                self._on_add_card,
                self.on_open_card,
                self._on_drag_move,
                self._on_drag_end,
            )
            self.columns[status] = col
            sizer.Add(col, 1, wx.EXPAND | wx.ALL, 6)
        self.SetSizer(sizer)

    def show_page(self, page_id):
        self.page_id = page_id
        self.refresh()

    def refresh(self):
        grouped = {status: [] for status in COLUMNS}
        if self.page_id is not None:
            for pid, parent_id, title, status in self.store.pages():
                if parent_id == self.page_id:
                    col = status if status in grouped else COLUMNS[0]
                    grouped[col].append((pid, title))

        for status, col in self.columns.items():
            col.set_highlight(False)
            col.set_cards(grouped[status])
        self.Layout()

    def _column_at(self, screen_pos):
        for status, col in self.columns.items():
            if col.GetScreenRect().Contains(screen_pos):
                return status
        return None

    def _on_drag_move(self, screen_pos):
        hovered = self._column_at(screen_pos)
        for status, col in self.columns.items():
            col.set_highlight(status == hovered)

    def _on_drag_end(self, card_id, screen_pos):
        for col in self.columns.values():
            col.set_highlight(False)
        status = self._column_at(screen_pos)
        if status is None:
            return
        self._on_drop(card_id, status)

    def _on_drop(self, card_id, status):
        try:
            self.store.set_status(card_id, status)
        except StoreError as err:
            wx.MessageBox(f"Kart taşınamadı: {err}", "Veritabanı Hatası", wx.OK | wx.ICON_ERROR, self)
            return
        self.refresh()

    def _on_add_card(self, status):
        if self.page_id is None:
            return
        dlg = wx.TextEntryDialog(self, "Kart adı:", f"Yeni Kart ({status})")
        try:
            if dlg.ShowModal() != wx.ID_OK:
                return
            title = dlg.GetValue().strip()
        finally:
            dlg.Destroy()

        try:
            card_id = self.store.add_page(self.page_id, title)
            self.store.set_status(card_id, status)
        except StoreError as err:
            wx.MessageBox(f"Kart eklenemedi: {err}", "Veritabanı Hatası", wx.OK | wx.ICON_ERROR, self)
            return

        self.refresh()
        self.on_pages_changed(self.page_id)
