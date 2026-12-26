"""Görsel bloğu: genişliği sağ kenarından sürüklenir."""
import wx
from ui.theme import px

from ui.pictures import read_image
from ui.widgets import draw_round, draw_text, ui_font

EDGE = px(14)                   # sağ kenarın tutulabilen kısmı
SMALLEST = 10               # yüzde
MISSING = (px(300), px(60))         # dosyası bulunamayan görselin yerindeki kutu


class Picture(wx.Panel):
    def __init__(self, row):
        super().__init__(row)
        self.row, self.editor = row, row.GetParent()
        self.block = self.image = self.bitmap = None
        self.percent = 0        # görünen genişlik, sayfanın yüzdesi; 0: görselin kendi boyu
        self.selected = self.hovered = False
        self.SetBackgroundStyle(wx.BG_STYLE_PAINT)
        self.Bind(wx.EVT_PAINT, self.on_paint)
        if not self.editor.readonly:
            self.Bind(wx.EVT_LEFT_DOWN, self.on_press)
            self.Bind(wx.EVT_LEFT_UP, self.on_release)
            self.Bind(wx.EVT_MOTION, self.on_motion)
            self.Bind(wx.EVT_LEAVE_WINDOW, lambda event: (event.Skip(), self.set_hovered(False)))
            self.Bind(wx.EVT_MOUSE_CAPTURE_LOST, lambda event: None)

    def show(self, block, theme, back, font):
        if self.block is None or block.image != self.block.image:
            images = self.editor.pages and self.editor.pages.images
            self.image, self.bitmap = read_image(images.load(block.image)) if images else None, None
        self.block, self.theme, self.percent = block, theme, block.size
        self.selected = back == theme["select"]
        self.SetBackgroundColour(back)
        self.Refresh()

    def size(self):
        """Çizilecek boy; hiçbir zaman sayfadan geniş olmaz."""
        room = self.row.content_width()
        if not self.image:
            return MISSING
        width = round(room * self.percent / 100) if self.percent else min(self.image.GetWidth(), room)
        width = max(min(width, room), 1)
        return width, max(round(self.image.GetHeight() * width / self.image.GetWidth()), 1)

    def fit_height(self):
        height = self.size()[1]
        changed = self.GetMinSize().height != height
        self.SetMinSize((-1, height))
        self.Refresh()
        return changed

    def on_paint(self, event):
        dc = wx.AutoBufferedPaintDC(self)
        dc.SetBackground(wx.Brush(self.GetBackgroundColour()))
        dc.Clear()
        width, height = self.size()
        if not self.image:
            draw_round(dc, wx.Rect(0, 0, width, height), px(6), self.theme["code"], self.theme["line"])
            dc.SetFont(ui_font())
            dc.SetTextForeground(self.theme["faint"])
            draw_text(dc, "Görsel bulunamadı", wx.Rect(px(16), 0, width - px(32), height))
            return
        if self.bitmap is None or self.bitmap.GetSize() != (width, height):
            self.bitmap = wx.Bitmap(self.image.Scale(width, height, wx.IMAGE_QUALITY_HIGH))
        dc.DrawBitmap(self.bitmap, 0, 0, True)
        if self.selected:
            dc.SetPen(wx.Pen(self.theme["accent"], 2))
            dc.SetBrush(wx.TRANSPARENT_BRUSH)
            dc.DrawRectangle(1, 1, width - 1, height - 1)
        if self.hovered or self.HasCapture():    # sürüklenecek yeri gösteren çubuk
            draw_round(dc, wx.Rect(width - px(10), max(height // 2 - px(24), 2), px(6), min(px(48), height - px(4))), 3, "white", self.theme["faint"])

    # --- Fare ---

    def set_hovered(self, hovered):
        if hovered != self.hovered:
            self.hovered = hovered
            self.Refresh()

    def on_edge(self, x):
        width = self.size()[0]
        return self.image is not None and width - EDGE <= x < width

    def on_press(self, event):
        if self.on_edge(event.GetPosition().x):
            self.CaptureMouse()
        else:
            self.editor.on_box_click(event)

    def on_motion(self, event):
        x = event.GetPosition().x
        self.set_hovered(x < self.size()[0])
        self.SetCursor(wx.Cursor(wx.CURSOR_SIZEWE if self.on_edge(x) or self.HasCapture() else wx.CURSOR_ARROW))
        if self.HasCapture():
            self.percent = min(max(round(100 * x / self.row.content_width()), SMALLEST), 100)
            if self.fit_height():
                self.editor.place_rows()

    def on_release(self, event):
        if self.HasCapture():
            self.ReleaseMouse()
            if self.percent != self.block.size:
                self.editor.resize_picture(self.row, self.percent)
