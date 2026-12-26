"""The "⋯" menu in the top bar: what can be done with the open page."""

from dataclasses import replace
from pathlib import Path

import wx

from core.csv_file import from_csv, to_csv
from core.database import Database
from core.markdown import from_markdown, to_markdown
from core.store import StoreError
from ui.block_menu import count_text
from ui.dialogs import ask, ask_change_password, ask_new_password, ask_password, show_error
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
        """The list of (name, action, icon) that show_menu expects."""
        frame, page_id = self.frame, self.frame.current_page_id
        if frame.lock_view.IsShown():
            return [("Unlock…", frame.lock_view.focus_box, "unlock")]
        items = [] if frame.database_view.IsShown() else self.look_items()
        if frame.database_view.IsShown():
            items += [("Turn into normal page", self.to_page, "page")]
        else:
            items += [
                ("Version history", self.open_history, "history"),
                ("Turn into database", self.to_database, "database"),
            ]
        items += [None, ("Import Markdown…", self.import_markdown, "import")]
        if frame.editor.IsShown():
            items.append(("Export Markdown…", self.export_markdown, "export"))
        items.append(("Import CSV…", self.import_csv, "import"))
        if frame.database_view.IsShown():
            items.append(("Export CSV…", self.export_csv, "export"))
        items += [None]
        if frame.locks.is_protected(page_id):
            items += [
                ("Lock now", lambda: frame.lock_page(page_id), "lock"),
                ("Change password…", lambda: self.change_password(page_id), "edit"),
                ("Remove password…", lambda: self.remove_password(page_id), "close"),
            ]
        else:
            items.append(("Lock with password…", lambda: self.set_password(page_id), "lock"))
        items += [None, ("Move to trash", lambda: frame.sidebar.delete_page(page_id), "trash")]
        if frame.editor.IsShown():
            blocks = frame.document.blocks
            items += [
                None,
                (
                    count_text(*frame.document.count(0, len(blocks) - 1)),
                    None,
                ),
            ]
        return items

    def look_items(self):
        look = self.frame.look

        def change(**values):
            return lambda: self.frame.set_look(replace(look, **values))

        return [
            (
                "Font",
                [
                    (name + "\t✓" * (look.font == font), change(font=font))
                    for name, font in (("Default", ""), ("Serif", "serif"), ("Mono", "mono"))
                ],
                "font",
            ),
            (
                "Small text\t" + ("on" if look.small else "off"),
                change(small=not look.small),
                "small",
            ),
            ("Full width\t" + ("on" if look.wide else "off"), change(wide=not look.wide), "wide"),
            None,
        ]

    # --- Passwords ---

    def set_password(self, page_id=None):
        page_id = self.frame.current_page_id if page_id is None else page_id
        if page_id is None:
            return
        if not self.frame.commit() or not self.frame.save_now():
            return
        if self.frame.locks.locked_ancestor(page_id) is not None:
            show_error(self.frame, "Unlock this page before changing its lock.")
            return
        password = ask_new_password(self.frame)
        if password is None:
            return
        try:
            self.frame.locks.set_password(page_id, password)
        except (StoreError, ValueError) as err:
            show_error(self.frame, f"Could not lock the page: {err}")
            return
        self.frame.sidebar.refresh()
        current = self.frame.current_page_id
        if current is not None and self.frame.locks.locked_ancestor(current) is not None:
            self.frame.open_page(current)
        else:
            if self.frame.database_view.IsShown():
                self.frame.database_view.refresh()
            self.frame._show_path()

    def change_password(self, page_id=None):
        page_id = self.frame.current_page_id if page_id is None else page_id
        if page_id is None:
            return
        result = ask_change_password(self.frame)
        if result is None:
            return
        old_password, new_password = result
        try:
            self.frame.locks.change_password(page_id, old_password, new_password)
        except (StoreError, ValueError) as err:
            show_error(self.frame, f"Could not change the password: {err}")

    def remove_password(self, page_id=None):
        page_id = self.frame.current_page_id if page_id is None else page_id
        if page_id is None:
            return
        password = ask_password(self.frame, "Enter password to remove lock")
        if password is None:
            return
        try:
            self.frame.locks.remove_password(page_id, password)
        except (StoreError, ValueError) as err:
            show_error(self.frame, f"Could not remove the password: {err}")
            return
        self.frame.sidebar.refresh()
        if self.frame.database_view.IsShown():
            self.frame.database_view.refresh()
        self.frame._show_path()

    # --- Version history and database ---

    def open_history(self):
        if not self.frame.save_now():
            return
        with HistoryDialog(
            self.frame, self.frame.history, self.frame.current_page_id, self.frame
        ) as dialog:
            dialog.CentreOnParent()
            if dialog.ShowModal() == wx.ID_OK:
                self.frame.editor.restore(dialog.chosen_blocks())  # can be undone with Ctrl+Z

    def to_database(self):
        self.convert(lambda page_id: self.frame.database_view.data.save(page_id, Database.new()))

    def to_page(self):
        if ask(
            self.frame,
            "The rows stay as pages, but all their values, such as Status and Date, "
            "will be deleted.\n"
            "This cannot be undone.",
            "Turn into normal page",
        ):
            self.convert(self.frame.database_view.data.remove)

    def convert(self, action):
        frame = self.frame
        if not frame.save_now():
            return
        try:
            action(frame.current_page_id)
        except StoreError as err:
            show_error(frame, f"Could not change the page: {err}")
            return
        frame.open_page(frame.current_page_id)
        frame.pages_changed()

    # --- Markdown ---

    def export_markdown(self):
        if not self.frame.save_now():  # the file must have the latest text and title
            return
        path = self.ask_save(".md", MARKDOWN)
        if path:
            self.write_file(path, to_markdown(self.title(), self.frame.document.blocks))

    def title(self):
        return self.frame.page_titles()[self.frame.current_page_id] or "Untitled"

    def ask_save(self, ending, kind):
        """Asks for the path to save to; None if it was cancelled."""
        name = "".join("_" if letter in '\\/:*?"<>|' else letter for letter in self.title())
        style = wx.FD_SAVE | wx.FD_OVERWRITE_PROMPT
        with wx.FileDialog(self.frame, "Export", "", name + ending, kind, style) as dialog:
            return dialog.GetPath() if dialog.ShowModal() == wx.ID_OK else None

    def ask_open(self, kind):
        with wx.FileDialog(
            self.frame, "Import", "", "", kind, wx.FD_OPEN | wx.FD_FILE_MUST_EXIST
        ) as dialog:
            return dialog.GetPath() if dialog.ShowModal() == wx.ID_OK else None

    def write_file(self, path, text):
        try:
            Path(path).write_text(text, encoding="utf-8")
            for block in self.frame.document.blocks:  # images go to the images folder next to it
                data = self.frame.images.load(block.image)
                if data:
                    (Path(path).parent / "images").mkdir(exist_ok=True)
                    (Path(path).parent / "images" / block.image).write_bytes(data)
        except OSError as err:
            show_error(self.frame, f"Could not write the file: {err}")

    def import_markdown(self):
        path = self.ask_open(MARKDOWN)
        if path:
            self.read_file(path)

    def read_file(self, path):
        """Opens a new page from a file.

        A "# Heading" line at the start becomes the title, because export writes it that way.
        """
        try:
            blocks = from_markdown(Path(path).read_text(encoding="utf-8-sig"))
            for block in blocks:
                file = Path(path).parent / "images" / block.image
                if block.image and file.is_file():
                    # The name comes from the content, so the link does not break
                    self.frame.images.add(file.read_bytes())
        except (OSError, ValueError) as err:
            show_error(self.frame, f"Could not read the file: {err}")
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
        """Writes the rows on the screen, after filtering and sorting."""
        view = self.frame.database_view
        view.commit()
        path = self.ask_save(".csv", CSV)
        if path:
            self.write_csv(path, to_csv(view.database, view.rows))

    def write_csv(self, path, text):
        try:
            # Lets Excel recognize Turkish letters
            Path(path).write_text(text, encoding="utf-8-sig", newline="")
        except OSError as err:
            show_error(self.frame, f"Could not write the file: {err}")

    def import_csv(self):
        path = self.ask_open(CSV)
        if path:
            self.read_csv(path)

    def read_csv(self, path):
        """Opens a new database page from a file, named after the file."""
        try:
            database, rows = from_csv(Path(path).read_text(encoding="utf-8-sig"))
        except (OSError, ValueError) as err:
            show_error(self.frame, f"Could not read the file: {err}")
            return
        page_id = self.frame.sidebar.change(self.add_database, Path(path).stem, database, rows)
        if page_id is not None:
            self.frame.open_page(page_id)

    def add_database(self, title, database, rows):
        page_id, data = self.store.add_page(None, title), self.frame.database_view.data
        data.save(page_id, database)
        data.add_rows(page_id, rows)
        return page_id
