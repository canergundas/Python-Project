import io
import unittest
from datetime import date
from unittest.mock import patch

import wx

from core.document import Block
from core.emojis import SECTIONS, find_emojis
from core.history import History
from core.images import Images
from core.page_look import Look, LookStore
from core.store import Store
from tests.test_menu import choose, labels
from ui.block_row import PAGE
from ui.date_picker import CELL, DatePicker
from ui.emoji_picker import EmojiPicker
from ui.main_frame import MainFrame
from ui.pictures import fill_area, read_image
from ui.theme import CODE_FONT, face

app = wx.GetApp() or wx.App()


def png(width=8, height=4):
    stream = io.BytesIO()
    wx.Image(width, height).SaveFile(stream, wx.BITMAP_TYPE_PNG)
    return stream.getvalue()


class LookStoreTest(unittest.TestCase):
    def setUp(self):
        self.store = Store(":memory:")
        self.addCleanup(self.store.close)
        self.looks = LookStore(self.store)

    def test_save_and_load(self):
        page = self.store.add_page(None, "A")
        self.assertEqual(self.looks.load(page), Look())
        look = Look("📚", "blue-purple", "serif", True, True)
        self.looks.save(page, look)
        self.assertEqual(LookStore(self.store).load(page), look)
        self.assertEqual(self.store.icons(), {page: "📚"})
        self.looks.save(page, Look())
        self.assertEqual(self.store.icons(), {})

    def test_duplicated_page_keeps_looks(self):
        page = self.store.add_page(None, "A")
        for icon in "🌱🌳":
            self.looks.save(self.store.add_page(page, "inner"), Look(icon))
        self.looks.save(page, Look("📚", "blue", "serif", True, True))
        copy = self.store.duplicate_page(page, self.looks.copy)
        self.assertEqual(self.looks.load(copy), self.looks.load(page))
        inside = [page_id for page_id, parent, _, _ in self.store.pages() if parent == copy]
        self.assertEqual(
            [self.looks.load(page_id).icon for page_id in [copy] + inside], ["📚", "🌱", "🌳"]
        )

    def test_cover_images_are_kept(self):
        History(self.store.db)
        images = Images(self.store.db)
        cover, unused = images.add(png()), images.add(png(9, 9))
        self.looks.save(self.store.add_page(None, "A"), Look(cover="image:" + cover))
        images.clean(self.looks.cover_images())
        self.assertIsNotNone(images.load(cover))
        self.assertIsNone(images.load(unused))

    def test_find_emojis(self):
        self.assertEqual(find_emojis("PYTHON"), [("Nature and animals", ["🐍"])])
        self.assertEqual(find_emojis("nosuchxy"), [])
        everything = [emoji for _, emojis in find_emojis("") for emoji in emojis]
        self.assertEqual(len(find_emojis("")), len(SECTIONS))
        self.assertEqual(len(set(everything)), len(everything))


class PageLookTest(unittest.TestCase):
    def setUp(self):
        self.store = Store(":memory:")
        self.addCleanup(self.store.close)
        self.page = self.store.add_page(None, "Page")
        self.other = self.store.add_page(None, "Other")
        self.store.save_blocks(
            self.other,
            [Block("page", "", page=self.page), Block("h1", "Header"), Block(text="text")],
        )
        self.frame = MainFrame(self.store)
        self.frame.SetPosition((-3000, 0))
        self.frame.ShowWithoutActivating()
        wx.Yield()
        self.addCleanup(lambda: (self.frame.timer.Stop(), self.frame.Destroy(), wx.Yield()))

    def test_icon_is_shown_everywhere(self):
        self.frame.open_page(self.page)
        self.frame.editor.head.change(icon="🚀")
        self.assertEqual(self.frame.looks.load(self.page).icon, "🚀")
        self.assertEqual(
            [row.icon for row in self.frame.sidebar.list.rows if row.kind == "page"],
            ["🚀", "page"],
        )
        path = [child.GetWindow().icon for child in self.frame.top_bar.path.GetChildren()]
        self.assertEqual(path, ["🚀"])
        self.frame.open_page(self.other)
        self.assertEqual(self.frame.look, Look())
        self.assertEqual(self.frame.editor.rows[0].marker.GetLabel(), "🚀")
        self.frame.open_page(self.page)
        self.frame.editor.head.change(icon="")
        self.frame.open_page(self.other)
        self.assertEqual(self.frame.editor.rows[0].marker.GetLabel(), PAGE)

    def test_cover_moves_title_down(self):
        self.frame.open_page(self.page)
        head, title = self.frame.editor.head, self.frame.editor.title
        before = title.GetPosition().y
        head.change(cover="blue")
        self.assertGreater(title.GetPosition().y, before + 100)
        head.change(cover=f"image:{self.frame.images.add(png())}")
        self.assertEqual(head.image.GetSize(), (8, 4))
        head.change(cover="image:99")  # a missing image does not break the page
        self.assertIsNone(head.image)
        head.change(cover="")
        self.assertEqual(title.GetPosition().y, before)

    def test_cover_menu(self):
        self.frame.open_page(self.page)
        head = self.frame.editor.head
        with patch(
            "ui.page_head.show_menu", lambda window, items, point: choose(items, "Color", "Blue")
        ):
            head.cover_menu()
        self.assertEqual(self.frame.look.cover, "blue")
        # The file dialog was cancelled
        with patch("ui.page_head.pick_image", lambda parent, images: None):
            head.pick_cover()
        self.assertEqual(self.frame.look.cover, "blue")

    def test_full_width_in_narrow_window(self):
        """The page has no spare margin here, so full width must not make it narrower."""
        self.frame.SetSize((900, 600))
        self.frame.open_page(self.other)
        wx.Yield()
        width = self.frame.editor.rows[2].box.GetSize().width
        choose(self.frame.page_menu.items(), "Full width")
        wx.Yield()
        self.assertGreaterEqual(self.frame.editor.rows[2].box.GetSize().width, width)

    @patch("ui.editor.PAGE_WIDTH", 400)  # leaves wide margins, also on a small screen
    def test_font_size_and_width(self):
        self.frame.open_page(self.other)
        editor = self.frame.editor
        box = editor.rows[2].box
        size, width = box.GetFont().GetFractionalPointSize(), box.GetSize().width
        choose(self.frame.page_menu.items(), "Font", "Mono")
        choose(self.frame.page_menu.items(), "Small text")
        choose(self.frame.page_menu.items(), "Full width")
        wx.Yield()
        self.assertEqual(
            self.frame.looks.load(self.other), Look(font="mono", small=True, wide=True)
        )
        self.assertEqual(
            {row.box.GetFont().GetFaceName() for row in editor.rows}, {face(CODE_FONT)}
        )
        self.assertLess(box.GetFont().GetFractionalPointSize(), size)
        self.assertGreater(box.GetSize().width, width)
        self.frame.open_page(self.page)
        self.assertNotEqual(editor.rows[0].box.GetFont().GetFaceName(), "Consolas")

    def test_database_page_has_head_too(self):
        self.frame.open_page(self.page)
        self.frame.page_menu.to_database()
        self.frame.database_head.change(icon="📋")
        self.assertEqual(self.frame.looks.load(self.page).icon, "📋")
        self.assertNotIn("Small text", labels(self.frame.page_menu.items()))


class PickerTest(unittest.TestCase):
    def test_search_and_keys(self):
        parent = wx.Frame(None)
        self.addCleanup(parent.Destroy)
        picked = []
        picker = EmojiPicker(parent, picked.append, True)
        picker.box.SetValue("rocket")
        self.assertEqual(picker.list.emojis, ["🚀"])
        picker.box.SetValue("")
        for key in (wx.WXK_RIGHT, wx.WXK_DOWN, wx.WXK_LEFT, wx.WXK_RETURN):
            event = wx.KeyEvent(wx.wxEVT_CHAR_HOOK)
            event.SetKeyCode(key)
            picker.ProcessWindowEvent(event)
        expected = picker.list.emojis[10]
        wx.Yield()
        self.assertEqual(picked, [expected])


class DatePickerTest(unittest.TestCase):
    def open(self, stored):
        parent = wx.Frame(None)
        self.addCleanup(parent.Destroy)
        self.picked = []
        return DatePicker(parent, stored, self.picked.append)

    def test_write_and_step(self):
        picker = self.open("2026-12-31")
        self.assertEqual(
            (picker.box.GetValue(), picker.name.GetLabel()), ("31 December 2026", "December 2026")
        )
        picker.box.SetValue("5.2.2027")
        self.assertEqual(picker.name.GetLabel(), "February 2027")
        picker.on_key(wx.WXK_DOWN)
        self.assertEqual(picker.written(), "2027-02-12")
        picker.step_month(-2)
        self.assertEqual(picker.name.GetLabel(), "December 2026")
        picker.box.SetValue("tomorrow")
        self.assertIsNone(picker.written())

    def test_click(self):
        picker = self.open("2027-01-05")
        self.assertEqual(picker.month.at(wx.Point(CELL * 4 + 5, CELL + 5)), date(2027, 1, 1))
        self.assertIsNone(picker.month.at(wx.Point(5, 5)))
        picker.month.on_pick(date(2027, 1, 1))
        wx.Yield()
        self.assertEqual(self.picked, ["2027-01-01"])


class PicturesTest(unittest.TestCase):
    def test_read_and_fill(self):
        self.assertIsNone(read_image(b"damaged"))
        self.assertIsNone(read_image(None))
        image = read_image(png(8, 4))
        self.assertEqual(fill_area(image, 100, 20).GetSize(), (100, 20))
        self.assertEqual(fill_area(image, 20, 100).GetSize(), (20, 100))


if __name__ == "__main__":
    unittest.main()
