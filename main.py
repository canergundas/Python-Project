import argparse
import ctypes
import sqlite3
import sys
from contextlib import suppress
from pathlib import Path

import wx

# Keeps text sharp at scales such as 125%; must be set before ui/theme.py reads the scale
if sys.platform == "win32":
    ctypes.windll.shcore.SetProcessDpiAwareness(1)

from core.backup import daily_backup
from core.notes_file import default_notes_file
from core.settings import Settings
from core.store import NewerFileError, Store, StoreError
from ui.dialogs import show_error
from ui.main_frame import MainFrame
from ui.single_window import claim_notes


def main():
    parser = argparse.ArgumentParser(description="Notion Clone")
    parser.add_argument(
        "file",
        nargs="?",
        type=Path,
        default=default_notes_file(Path.home()),
        help="notes file (.db) to open; made if it does not exist (default: %(default)s)",
    )
    db_path = parser.parse_args().file
    db_path.parent.mkdir(parents=True, exist_ok=True)

    app = wx.App()
    app.SetAppName("Notion Clone")
    mark = claim_notes(db_path)  # kept in a variable until the program ends
    if not mark:
        show_error(None, "These notes are already open in another window.")
        return

    try:
        store = Store(str(db_path))
    except (StoreError, NewerFileError) as error:
        show_error(None, f"Could not open the notes file {db_path.name}: {error}")
        return
    with suppress(OSError, sqlite3.Error):  # the disk may be full; the notes must still open
        daily_backup(store.db, db_path.with_name(db_path.stem + "-backup"))
    # For the parts Windows draws (scrollbar, file dialog); must be set before the window is
    # created
    light = Settings(store.db).get("theme", "dark") == "light"
    app.SetAppearance(app.Appearance.Light if light else app.Appearance.Dark)
    frame = MainFrame(store)
    frame.images.clean(frame.looks.cover_images())
    frame.Show()
    app.MainLoop()


if __name__ == "__main__":
    main()
