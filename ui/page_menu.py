"""Üst çubuktaki "⋯" menüsü: açık sayfayla yapılan işler."""
from dataclasses import replace
from pathlib import Path

import wx

from core.csv_file import from_csv, to_csv
from core.database import Database
from core.markdown import from_markdown, to_markdown
from core.store import StoreError
from ui.dialogs import ask, show_error
from ui.history_dialog import HistoryDialog
from ui.menu import show_menu

MARKDOWN = "Markdown (*.md)|*.md"
CSV = "CSV (*.csv)|*.csv"


class PageMenu:
    def __init__(self, frame):
        self.frame = frame
        self.store = frame.store

    def show(self):
        show_menu(self.frame, self.items())

    def items(self):
        """show_menu'nün beklediği (ad, işlev, simge) listesi."""
        frame, page_id = self.frame, self.frame.current_page_id
        items = [] if frame.database_view.IsShown() else self.look_items()
        if frame.database_view.IsShown():
            items += [("Normal sayfaya çevir", self.to_page, "page")]
        else:
            items += [("Sürüm geçmişi", self.open_history, "history"), ("Veritabanına çevir", self.to_database, "database")]
        items += [None, ("Markdown içe aktar…", self.import_markdown, "import")]
        if frame.editor.IsShown():
            items.append(("Markdown dışa aktar…", self.export_markdown, "export"))
        items.append(("CSV içe aktar…", self.import_csv, "import"))
        if frame.database_view.IsShown():
            items.append(("CSV dışa aktar…", self.export_csv, "export"))
        items += [None, ("Çöp kutusuna taşı", lambda: frame.sidebar.delete_page(page_id), "trash")]
        if frame.editor.IsShown():
            blocks = frame.document.blocks
            items += [None, ("{} kelime, {} karakter".format(*frame.document.count(0, len(blocks) - 1)), None)]
        return items

    def look_items(self):
        look = self.frame.look

        def change(**values):
            return lambda: self.frame.set_look(replace(look, **values))

        return [
            ("Yazı tipi", [(name + "\t✓" * (look.font == font), change(font=font))
                           for name, font in (("Varsayılan", ""), ("Serif", "serif"), ("Mono", "mono"))], "font"),
            ("Küçük yazı\t" + ("on" if look.small else "off"), change(small=not look.small), "small"),
            ("Tam genişlik\t" + ("on" if look.wide else "off"), change(wide=not look.wide), "wide"),
            None,
        ]

    # --- Sürüm geçmişi ve veritabanı ---

    def open_history(self):
        if not self.frame.save_now():
            return
        with HistoryDialog(self.frame, self.frame.history, self.frame.current_page_id, self.frame) as dialog:
            dialog.CentreOnParent()
            if dialog.ShowModal() == wx.ID_OK:
                self.frame.editor.restore(dialog.chosen_blocks())    # Ctrl+Z ile vazgeçilebilir

    def to_database(self):
        self.convert(lambda page_id: self.frame.database_view.data.save(page_id, Database.new()))

    def to_page(self):
        if ask(self.frame, "Satırlar sayfa olarak kalır, ama Durum ve Tarih gibi bütün değerleri silinir.\n"
                           "Bu işlem geri alınamaz.", "Normal sayfaya çevir"):
            self.convert(self.frame.database_view.data.remove)

    def convert(self, action):
        frame = self.frame
        if not frame.save_now():
            return
        try:
            action(frame.current_page_id)
        except StoreError as err:
            show_error(frame, f"Sayfa çevrilemedi: {err}")
            return
        frame.open_page(frame.current_page_id)
        frame.pages_changed()

    # --- Markdown ---

    def export_markdown(self):
        if not self.frame.save_now():    # yazılan son hâl ve sayfa adı dosyaya girsin
            return
        path = self.ask_save(".md", MARKDOWN)
        if path:
            self.write_file(path, to_markdown(self.title(), self.frame.document.blocks))

    def title(self):
        return self.frame.page_titles()[self.frame.current_page_id] or "Adsız"

    def ask_save(self, ending, kind):
        """Kaydedilecek yolu sorar; vazgeçilirse None."""
        name = "".join("_" if letter in '\\/:*?"<>|' else letter for letter in self.title())
        style = wx.FD_SAVE | wx.FD_OVERWRITE_PROMPT
        with wx.FileDialog(self.frame, "Dışa aktar", "", name + ending, kind, style) as dialog:
            return dialog.GetPath() if dialog.ShowModal() == wx.ID_OK else None

    def ask_open(self, kind):
        with wx.FileDialog(self.frame, "İçe aktar", "", "", kind, wx.FD_OPEN | wx.FD_FILE_MUST_EXIST) as dialog:
            return dialog.GetPath() if dialog.ShowModal() == wx.ID_OK else None

    def write_file(self, path, text):
        try:
            Path(path).write_text(text, encoding="utf-8")
            for block in self.frame.document.blocks:    # görseller yanındaki images klasörüne
                data = self.frame.images.load(block.image)
                if data:
                    (Path(path).parent / "images").mkdir(exist_ok=True)
                    (Path(path).parent / "images" / block.image).write_bytes(data)
        except OSError as err:
            show_error(self.frame, f"Dosya yazılamadı: {err}")

    def import_markdown(self):
        path = self.ask_open(MARKDOWN)
        if path:
            self.read_file(path)

    def read_file(self, path):
        """Dosyadan yeni bir sayfa açar. Baştaki "# Başlık" satırı sayfa adı olur, çünkü dışa aktarırken öyle yazılır."""
        try:
            blocks = from_markdown(Path(path).read_text(encoding="utf-8-sig"))
            for block in blocks:
                file = Path(path).parent / "images" / block.image
                if block.image and file.is_file():
                    self.frame.images.add(file.read_bytes())    # adı içeriğinden geldiği için bağlantı bozulmaz
        except (OSError, ValueError) as err:
            show_error(self.frame, f"Dosya okunamadı: {err}")
            return
        title = blocks.pop(0).text if blocks and blocks[0].type == "h1" else Path(path).stem
        page_id = self.frame.sidebar.change(self.add_page, title, blocks)
        if page_id is not None:
            self.frame.open_page(page_id)

    def add_page(self, title, blocks):
        page_id = self.store.add_page(None, title)
        self.store.save_blocks(page_id, blocks)
        return page_id

    # --- CSV ---

    def export_csv(self):
        """Ekranda görünen satırları, yani filtre ve sıralamadan sonrakileri yazar."""
        view = self.frame.database_view
        view.commit()
        path = self.ask_save(".csv", CSV)
        if path:
            self.write_csv(path, to_csv(view.database, view.rows))

    def write_csv(self, path, text):
        try:
            Path(path).write_text(text, encoding="utf-8-sig", newline="")    # Excel Türkçe harfleri bununla tanır
        except OSError as err:
            show_error(self.frame, f"Dosya yazılamadı: {err}")

    def import_csv(self):
        path = self.ask_open(CSV)
        if path:
            self.read_csv(path)

    def read_csv(self, path):
        """Dosyadan, adı dosyanın adı olan yeni bir veritabanı sayfası açar."""
        try:
            database, rows = from_csv(Path(path).read_text(encoding="utf-8-sig"))
        except (OSError, ValueError) as err:
            show_error(self.frame, f"Dosya okunamadı: {err}")
            return
        page_id = self.frame.sidebar.change(self.add_database, Path(path).stem, database, rows)
        if page_id is not None:
            self.frame.open_page(page_id)

    def add_database(self, title, database, rows):
        page_id, data = self.store.add_page(None, title), self.frame.database_view.data
        data.save(page_id, database)
        data.add_rows(page_id, rows)
        return page_id
