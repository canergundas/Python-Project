"""Ana pencereyi ekran dışında, bellekteki veritabanıyla sınar."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import wx

from core.csv_file import to_csv
from core.database import Database
from core.document import Block
from core.store import Store, StoreError
from tests import test_menu
from ui.main_frame import MainFrame
from ui.quick_find import QuickFind
from ui.theme import LIGHT, use_theme
from ui.trash_dialog import TrashDialog

app = wx.GetApp() or wx.App()


class FrameCase(unittest.TestCase):
    def setUp(self):
        self.errors, self.questions, self.yes = [], [], True
        for module in ("sidebar", "main_frame", "page_menu", "trash_dialog"):
            self.patch(f"ui.{module}.show_error", lambda parent, message: self.errors.append(message))
            self.patch(f"ui.{module}.ask", self.ask)
        self.store = Store(":memory:")
        self.addCleanup(self.store.close)
        self.alfa = self.add("Alfa", Block(text="alfa yazısı"))
        self.beta = self.add("Beta", Block(text="beta yazısı"))
        self.ic = self.add("İç", Block(text="iç yazı"), parent=self.alfa)
        self.open_frame()

    def patch(self, name, value):
        patcher = patch(name, value)
        patcher.start()
        self.addCleanup(patcher.stop)

    def ask(self, parent, message, yes):
        self.questions.append(message)
        return self.yes

    def add(self, title, *blocks, parent=None):
        page_id = self.store.add_page(parent, title)
        self.store.save_blocks(page_id, blocks)
        return page_id

    def open_frame(self):
        self.frame = MainFrame(self.store)
        self.frame.SetPosition((-3000, 0))
        self.addCleanup(self.close_frame)
        self.frame.ShowWithoutActivating()
        wx.Yield()

    def close_frame(self):
        for frame in wx.GetTopLevelWindows():
            if isinstance(frame, MainFrame):
                frame.timer.Stop()
                frame.Destroy()
        wx.Yield()

    def write(self, text):
        self.frame.document.set_text(0, text, len(text))
        self.frame.editor.sync()
        self.frame.on_editor_change()

    def text(self, page_id):
        return "\n".join(block.text for block in self.store.load_blocks(page_id))

    def title(self, page_id):
        return self.frame.page_titles()[page_id]


class PageTest(FrameCase):
    def test_open_and_save(self):
        self.assertEqual(self.frame.current_page_id, self.alfa)
        self.write("değişti")
        self.assertTrue(self.frame.timer.IsRunning())
        self.assertTrue(self.frame.open_page(self.beta))
        self.assertEqual(self.text(self.alfa), "değişti")
        self.assertEqual(self.text(self.beta), "beta yazısı")

    def test_unreadable_page(self):
        """Okunamayan sayfanın üstüne eski sayfanın yazısı kaydedilmez."""
        with patch.object(self.store, "load_blocks", side_effect=StoreError("bozuk")):
            self.assertFalse(self.frame.open_page(self.beta))
        self.assertEqual(len(self.errors), 1)
        self.assertEqual(self.frame.current_page_id, self.alfa)
        self.write("yeni yazı")
        self.frame.save_now()
        self.assertEqual((self.text(self.alfa), self.text(self.beta)), ("yeni yazı", "beta yazısı"))

    def test_save_error(self):
        with patch.object(self.store, "save_blocks", side_effect=StoreError("kilitli")):
            self.write("önemli")
            self.assertFalse(self.frame.save_now())
            self.assertFalse(self.frame.save_now())
            self.assertFalse(self.frame.open_page(self.beta))
        self.assertEqual(len(self.errors), 1)    # kutu bir kez, çubuktaki yazı kayıt düzelene kadar
        self.assertIn("Kaydedilemedi", self.frame.top_bar.error.GetLabel())
        self.assertEqual(self.frame.current_page_id, self.alfa)
        self.assertTrue(self.frame.save_now())
        self.assertEqual(self.frame.top_bar.error.GetLabel(), "")
        self.assertEqual(self.text(self.alfa), "önemli")

    def test_title(self):
        self.frame.editor.title.SetValue("Yeni ad")
        self.assertIn("Yeni ad", [row.title for row in self.frame.sidebar.list.rows])
        self.frame.pages_changed()    # kaydedilmemiş ad eskisiyle ezilmez
        self.assertEqual(self.title(self.alfa), "Yeni ad")
        self.assertEqual(self.frame.editor.title.GetValue(), "Yeni ad")

    def test_rename_and_move_keep_undo(self):
        self.write("değişti")
        self.frame.sidebar.rename_page(self.alfa, "Başka ad")
        self.frame.sidebar.move_page(self.beta, self.alfa)
        self.assertEqual(self.frame.editor.title.GetValue(), "Başka ad")
        self.assertEqual(self.frame.current_page_id, self.alfa)    # taşınan sayfa açılmaz
        self.frame.editor.undo()
        self.frame.save_now()
        self.assertEqual(self.text(self.alfa), "alfa yazısı")

    def test_add_page(self):
        self.frame.sidebar.add_page(self.beta)
        new = self.frame.current_page_id
        self.assertEqual(self.title(new), "")
        self.assertEqual(self.frame.sidebar.list.path(new), [self.beta, new])
        linked = self.frame.create_page("Bağlantılı")    # editör çağırır, açık sayfa değişmez
        self.assertEqual(self.frame.current_page_id, new)
        self.assertEqual(self.frame.sidebar.list.parents[linked], new)

    def test_delete(self):
        self.frame.open_page(self.ic)
        self.frame.sidebar.delete_page(self.alfa)    # üst sayfasıyla birlikte açık sayfa da gider
        self.assertEqual(self.frame.current_page_id, self.beta)
        self.yes = False
        self.frame.sidebar.delete_page(self.beta, confirm=True)
        self.assertEqual(len(self.questions), 1)
        self.assertIn(self.beta, self.frame.page_titles())

    def test_duplicate(self):
        data = self.frame.database_view.data
        data.save(self.alfa, Database.new())
        data.set_value(self.alfa, self.ic, 1, "Bitti")
        self.frame.sidebar.duplicate_page(self.alfa)
        copy = self.frame.current_page_id
        self.assertEqual(self.title(copy), "Alfa (kopya)")
        self.assertEqual(self.frame.sidebar.list.children[None], [self.alfa, copy, self.beta])
        self.assertEqual([(row.title, row.values) for row in data.rows(copy)], [("İç", {1: "Bitti"})])

    def test_empty(self):
        for page_id in (self.alfa, self.beta):
            self.frame.sidebar.delete_page(page_id)
        self.assertIsNone(self.frame.current_page_id)
        self.assertTrue(self.frame.empty.IsShown())
        self.assertFalse(self.frame.editor.IsShown())
        self.frame.undo("Undo")
        self.frame.sidebar.add_page()
        self.assertTrue(self.frame.editor.IsShown())

    def test_back_and_forward(self):
        for page_id in (self.beta, self.ic):
            self.frame.open_page(page_id)
        self.frame.sidebar.delete_page(self.beta)
        self.frame.go(-1)    # silinen Beta atlanır
        self.assertEqual(self.frame.current_page_id, self.alfa)
        self.frame.go(-1)
        self.assertEqual(self.frame.current_page_id, self.alfa)
        self.frame.go(1)
        self.assertEqual(self.frame.current_page_id, self.ic)

    def test_page_after_going_back_is_remembered(self):
        self.frame.open_page(self.beta)
        self.frame.go(-1)
        self.frame.Destroy()
        self.open_frame()
        self.assertEqual(self.frame.current_page_id, self.alfa)
        self.assertEqual(self.store.recent()[0][0], self.alfa)

    def test_back_button_state(self):
        bar = self.frame.top_bar
        self.assertEqual((bar.back.IsEnabled(), bar.forward.IsEnabled()), (False, False))
        self.frame.open_page(self.beta)
        self.assertEqual((bar.back.IsEnabled(), bar.forward.IsEnabled()), (True, False))
        self.frame.go(-1)
        self.assertEqual((bar.back.IsEnabled(), bar.forward.IsEnabled()), (False, True))

    def test_remembered_state(self):
        self.frame.open_page(self.ic)
        self.frame.sidebar.set_width(320)
        self.frame._remember()
        self.frame.Destroy()
        self.open_frame()
        self.assertEqual(self.frame.current_page_id, self.ic)
        self.assertEqual(self.frame.sidebar.GetSize().width, 320)
        self.assertIn("İç", [row.title for row in self.frame.sidebar.list.rows])

    def test_theme(self):
        self.write("kaydedilmemiş")
        self.addCleanup(use_theme, "dark")
        with patch("ui.main_frame.MainFrame.Show"):
            self.frame.toggle_theme()
        self.assertEqual(self.text(self.alfa), "kaydedilmemiş")
        self.open_frame()
        self.assertEqual(self.frame.editor.GetBackgroundColour(), wx.Colour(LIGHT["back"]))
        self.assertEqual(self.frame.sidebar.GetBackgroundColour(), wx.Colour(LIGHT["side"]))

    def test_favorite_and_path(self):
        self.frame.open_page(self.ic)
        self.frame.toggle_favorite()
        self.assertEqual(self.store.favorites(), [(self.ic, "İç")])
        self.assertEqual(self.frame.top_bar.star.icon, "star_on")
        labels = [item.GetWindow().GetLabel() for item in self.frame.top_bar.path.GetChildren()]
        self.assertEqual(labels, ["Alfa", "/", "İç"])

    def test_narrow_bar(self):
        """Uzun yol, dar pencerede hata yazısını ve düğmeleri dışarı itmez."""
        for _ in range(4):
            self.frame.sidebar.change(self.store.rename_page, self.frame.current_page_id, "uzun ad " * 5)
            self.frame.sidebar.add_page(self.frame.current_page_id)
        self.frame.SetSize(self.frame.GetMinSize())
        bar = self.frame.top_bar
        bar.set_error("Kaydedilemedi, yeniden deneniyor")
        self.assertGreaterEqual(bar.error.GetSize().width, bar.error.GetBestSize().width)
        self.assertLessEqual(bar.more.GetRect().right, bar.GetClientSize().width)

    def test_sidebar_toggle(self):
        self.frame.toggle_sidebar()
        self.assertFalse(self.frame.sidebar.IsShown())
        self.assertTrue(self.frame.top_bar.show_sidebar.IsShown())
        self.frame.toggle_sidebar()
        self.assertTrue(self.frame.sidebar.IsShown())


class DatabaseTest(FrameCase):
    def test_convert(self):
        menu = self.frame.page_menu
        menu.to_database()
        self.assertTrue(self.frame.database_view.IsShown())
        self.assertFalse(self.frame.editor.IsShown())
        self.assertIn(self.alfa, self.frame.sidebar.list.databases)
        self.yes = False
        menu.to_page()
        self.assertTrue(self.frame.is_database(self.alfa))
        self.yes = True
        menu.to_page()
        self.assertFalse(self.frame.is_database(self.alfa))
        self.assertEqual(self.frame.document.blocks[0].text, "alfa yazısı")

    def test_undo_hidden_editor(self):
        """Veritabanı görünürken Ctrl+Z, arkadaki sayfayı değiştirmez."""
        self.write("değişti")
        self.frame.database_view.data.save(self.beta, Database.new())
        self.frame.open_page(self.beta)
        self.frame.undo("Undo")
        self.assertFalse(self.frame.dirty)
        self.assertEqual((self.text(self.alfa), self.text(self.beta)), ("değişti", "beta yazısı"))

    def test_title(self):
        self.frame.page_menu.to_database()
        self.frame.database_title.SetValue("Ödevler")
        self.frame.database_view.new_row()    # listeyi yeniler; yazılan ad kaybolmamalı
        self.assertEqual(self.title(self.alfa), "Ödevler")
        self.assertEqual(self.frame.database_title.GetValue(), "Ödevler")
        self.assertEqual(self.text(self.alfa), "alfa yazısı")


class MenuTest(FrameCase):
    def test_items(self):
        labels = test_menu.labels(self.frame.page_menu.items())
        self.assertIn("Sürüm geçmişi", labels)
        self.assertIn("2 kelime, 11 karakter", labels)

    def test_backlinks(self):
        self.store.save_blocks(self.beta, [Block("page", "Alfa", page=self.alfa)])
        self.assertFalse(self.frame.editor.links.IsShown())
        self.frame.open_page(self.alfa)
        self.assertEqual(self.frame.editor.links.GetLabel(), "1 geri bağlantı")
        with patch("ui.editor.show_menu", lambda window, items, point: test_menu.choose(items, "Beta")):
            self.frame.editor.open_backlinks()
        self.assertEqual(self.frame.current_page_id, self.beta)

    def test_history(self):
        self.write("")
        self.frame.save_now()
        version = self.frame.history.versions(self.alfa)[-1][0]
        self.frame.editor.restore(self.frame.history.load(version))
        self.frame.save_now()
        self.assertEqual(self.text(self.alfa), "alfa yazısı")

    def test_markdown(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "sayfa.md"
            self.frame.page_menu.write_file(path, "# Ğüzel\n\n- madde\n")
            self.frame.page_menu.read_file(path)
            self.assertEqual(self.frame.title, "Ğüzel")
            self.assertEqual(self.frame.document.blocks, [Block("bullet", "madde")])
            path.write_bytes(b"\xff\xfe\xfa")
            count = len(self.frame.page_titles())
            self.frame.page_menu.read_file(path)
            self.assertEqual(len(self.errors), 1)
            self.assertEqual(len(self.frame.page_titles()), count)


class PropertyTest(FrameCase):
    def setUp(self):
        super().setUp()
        data = self.frame.database_view.data
        self.base = self.add("Ödevler")
        database = Database.new()
        for name, type in (("Puan", "number"), ("Tamam", "checkbox"), ("Etiket", "multi_select")):
            database.add_property(name, type, ["a", "b"] if type == "multi_select" else None)
        data.save(self.base, database)
        self.row = self.add("Rapor", Block(text="içerik"), parent=self.base)
        self.frame.pages_changed()
        self.frame.open_page(self.row)
        self.panel = self.frame.editor.properties
        self.panel.popup = lambda items, point: setattr(self, "menu", items)
        self.panel.pick_date = lambda stored, on_pick, point: on_pick("2027-01-05")
        self.panel.show_error = self.errors.append

    def values(self):
        return self.frame.database_view.data.rows(self.base)[0].values

    def write(self, n, text):
        self.panel.edit(n)
        self.panel.box.SetValue(text)

    def test_change_values(self):
        self.assertTrue(self.panel.IsShown())
        self.panel.edit(0)
        test_menu.choose(self.menu, "Bitti")
        self.panel.edit(1)
        self.write(2, "7,5")
        self.panel.commit()
        self.panel.edit(3)
        self.panel.edit(4)
        test_menu.choose(self.menu, "b")
        self.panel.ask_text = lambda title: "c"
        self.panel.edit(4)
        test_menu.choose(self.menu, "Yeni seçenek…")
        self.assertEqual(self.values(), {1: "Bitti", 2: "2027-01-05", 3: "7.5", 4: "1", 5: "b\nc"})
        self.panel.edit(3)
        self.assertNotIn(4, self.values())

    def test_half_written_value_is_kept(self):
        self.write(2, "12")
        self.frame.open_page(self.base)
        self.assertEqual(self.values(), {3: "12"})
        self.assertEqual(self.frame.database_view.rows[0].values, {3: "12"})
        self.frame.open_page(self.alfa)
        self.assertFalse(self.panel.IsShown())

    def test_wrong_value(self):
        self.write(2, "on")
        self.panel.commit()
        wx.Yield()
        self.assertEqual((self.values(), len(self.errors)), ({}, 1))

    def test_late_menu_does_not_touch_other_page(self):
        self.panel.edit(0)
        self.frame.open_page(self.alfa)
        test_menu.choose(self.menu, "Bitti")
        self.assertEqual(self.values(), {})


class DatabaseChangesTest(FrameCase):
    def test_row_renamed_or_deleted_in_sidebar(self):
        base = self.add("Ödevler")
        self.frame.database_view.data.save(base, Database.new())
        first, second = self.add("a", parent=base), self.add("b", parent=base)
        self.frame.pages_changed()
        self.frame.open_page(base)
        self.frame.sidebar.rename_page(first, "yeni")
        wx.Yield()
        self.assertEqual([row.title for row in self.frame.database_view.rows], ["yeni", "b"])
        self.frame.sidebar.change(self.store.trash_page, second)
        wx.Yield()
        self.assertEqual([row.title for row in self.frame.database_view.rows], ["yeni"])


class CsvTest(FrameCase):
    def test_round_trip(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "Dersler.csv"
            path.write_text("Ad;Puan;Tarih\nPython;10;5 Ocak 2027\nİngilizce;7,5;\n", encoding="utf-8-sig")
            self.frame.page_menu.read_csv(path)
            self.assertEqual(self.frame.title, "Dersler")
            view = self.frame.database_view
            self.assertTrue(view.IsShown())
            self.assertEqual([p.type for p in view.database.properties], ["number", "date"])
            self.frame.page_menu.write_csv(path, to_csv(view.database, view.rows))
            self.assertEqual(path.read_bytes()[:3], b"\xef\xbb\xbf")
            self.assertEqual(path.read_text(encoding="utf-8-sig").split("\n")[2], 'İngilizce,"7,5",')
            path.write_text("", encoding="utf-8")
            self.frame.page_menu.read_csv(path)
            self.assertEqual(len(self.errors), 1)
        self.assertIn("CSV dışa aktar…", test_menu.labels(self.frame.page_menu.items()))


class PopupTest(FrameCase):
    def press(self, dialog, key):
        event = wx.KeyEvent(wx.wxEVT_CHAR_HOOK)
        event.SetKeyCode(key)
        dialog.on_key(event)

    def test_quick_find(self):
        dialog = QuickFind(self.frame, self.store, self.frame.sidebar.list)
        self.addCleanup(dialog.Destroy)
        dialog.EndModal = lambda code: None    # pencere testte modal açılmaz
        self.assertEqual([page[0] for page in dialog.list.pages], [self.alfa])
        dialog.box.SetValue("YAZI")
        self.assertEqual({page[1:3] for page in dialog.list.pages},
                         {("Alfa", "alfa yazısı"), ("İç", "iç yazı"), ("Beta", "beta yazısı")})
        self.press(dialog, wx.WXK_DOWN)
        self.press(dialog, wx.WXK_RETURN)
        self.assertEqual(dialog.page_id, dialog.list.pages[1][0])
        dialog.box.SetValue("olmayan")
        self.assertEqual(dialog.message.GetLabel(), "Sonuç yok")

    def test_delete_after_search(self):
        """Aramadan açılan sayfa listede de seçilidir; Delete başka sayfayı silmez."""
        self.frame.open_page(self.beta)
        pages = self.frame.sidebar.list
        self.assertEqual(pages.rows[pages.GetSelection()].id, self.beta)
        event = wx.KeyEvent(wx.wxEVT_KEY_DOWN)
        event.SetKeyCode(wx.WXK_DELETE)
        pages.GetEventHandler().ProcessEvent(event)
        self.assertEqual(list(self.frame.page_titles()), [self.alfa, self.ic])

    def test_question_keeps_popup_open(self):
        dialog = TrashDialog(self.frame, self.store)
        self.addCleanup(dialog.Destroy)
        closed = []
        dialog.close = lambda: closed.append(True)
        dialog.IsActive = lambda: False
        dialog.Disable()    # soru kutusu açıkken wx böyle yapar
        dialog.close_if_left()
        self.assertEqual(closed, [])
        dialog.Enable()
        dialog.close_if_left()
        self.assertEqual(closed, [True])

    def test_trash(self):
        self.frame.sidebar.delete_page(self.beta)
        self.frame.sidebar.delete_page(self.alfa)
        dialog = TrashDialog(self.frame, self.store)
        self.addCleanup(dialog.Destroy)
        dialog.box.SetValue("beta")
        self.assertEqual([page[0] for page in dialog.list.pages], [self.beta])
        self.press(dialog, wx.WXK_RETURN)
        self.assertIn(self.beta, self.frame.page_titles())
        dialog.box.SetValue("alfa")
        dialog.box.SetInsertionPointEnd()    # imleç yazının içindeyken Delete harf siler
        self.yes = False
        self.press(dialog, wx.WXK_DELETE)
        self.assertEqual(len(self.store.trashed_pages()), 2)
        self.yes = True
        self.press(dialog, wx.WXK_DELETE)
        self.assertEqual(self.store.trashed_pages(), [])
        self.assertTrue(dialog.changed)


if __name__ == "__main__":
    unittest.main()
