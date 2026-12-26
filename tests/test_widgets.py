"""Simgelerin gerçekten çizildiğini sınar. Çizim olayındaki hatayı wx yalnızca ekrana yazar, test görmez; bu yüzden burada yakalanır."""
import unittest
from unittest.mock import patch

import wx

from core.page_look import Look
from tests.test_page_list import Actions
from ui.emoji_picker import EmojiPicker
from ui.page_head import PageHead
from ui.page_list import PageList
from ui.widgets import FlatButton, draw_emoji, emoji_bitmap

app = wx.GetApp() or wx.App()


class EmojiPaintTest(unittest.TestCase):
    def setUp(self):
        self.frame = wx.Frame(None, size=(400, 400))
        self.addCleanup(self.frame.Destroy)

    def check_paint(self, window):
        """Pencereyi hemen çizdirir: emoji çizilmiş ve hiç hata çıkmamış olmalı."""
        errors, drawn = [], []

        def draw(dc, emoji, rect, size):
            draw_emoji(dc, emoji, rect, size)
            drawn.append(emoji)

        window.SetSize(400, 300)
        self.frame.ShowWithoutActivating()
        with patch("sys.excepthook", lambda kind, error, trace: errors.append(repr(error))), \
                patch("ui.widgets.draw_emoji", draw):
            window.Refresh()
            window.Update()
        self.assertEqual(errors, [])
        self.assertIn("📚", drawn)

    def test_background_stays(self):
        bitmap = wx.Bitmap(60, 60)
        dc = wx.MemoryDC(bitmap)
        dc.SetBackground(wx.Brush("red"))
        dc.Clear()
        draw_emoji(dc, "📚", wx.Rect(10, 10, 40, 40), 16)
        dc.SelectObject(wx.NullBitmap)
        image = bitmap.ConvertToImage()
        colors = {tuple(image.GetData()[i:i + 3]) for i in range(0, 3 * 60 * 60, 3)}
        self.assertEqual((image.GetRed(0, 0), image.GetGreen(0, 0), image.GetBlue(0, 0)), (255, 0, 0))
        self.assertGreater(len(colors), 1)    # emoji de çizilmiş

    def test_emoji_grows_with_screen(self):
        normal = emoji_bitmap.__wrapped__("📚", 40).GetWidth()    # __wrapped__: saklanan eski resim gelmesin
        with patch("ui.widgets.SCALE", 1.5):
            self.assertAlmostEqual(emoji_bitmap.__wrapped__("📚", 40).GetWidth(), normal * 1.5, delta=2)

    def test_button(self):
        self.check_paint(FlatButton(self.frame, "Sayfa", "📚"))

    def test_page_list(self):
        pages = PageList(self.frame, Actions())
        pages.show_pages([(1, None, "Ders", None)], [], set(), {1: "📚"})
        self.check_paint(pages)

    def test_page_head(self):
        head = PageHead(self.frame, None, wx.TextCtrl(self.frame))
        head.look = Look("📚")
        self.check_paint(head)

    def test_emoji_picker(self):
        picker = EmojiPicker(self.frame, lambda emoji: None, True)
        self.addCleanup(picker.Destroy)
        picker.box.SetValue("kitap")
        picker.Show()
        self.check_paint(picker.list)
