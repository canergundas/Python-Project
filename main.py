import ctypes
import sqlite3
import sys
from pathlib import Path

import wx

if sys.platform == "win32":    # keeps text sharp at scales such as 125%; must be set before ui/theme.py reads the scale
    ctypes.windll.shcore.SetProcessDpiAwareness(1)

from core.backup import daily_backup
from core.notes_file import default_notes_file
from core.settings import Settings
from core.store import Store
from ui.main_frame import MainFrame


def main():
    if len(sys.argv) > 1:
        db_path = Path(sys.argv[1])
    else:
        db_path = default_notes_file(Path.home())
    db_path.parent.mkdir(parents=True, exist_ok=True)

    store = Store(str(db_path))
    try:
        daily_backup(store.db, db_path.with_name(db_path.stem + "-backup"))
    except (OSError, sqlite3.Error):    # the disk may be full; the notes must still open
        pass
    app = wx.App()
    app.SetAppName("Notion Clone")
    # For the parts Windows draws (scrollbar, file dialog); must be set before the window is created
    light = Settings(store.db).get("theme", "dark") == "light"
    app.SetAppearance(app.Appearance.Light if light else app.Appearance.Dark)
    frame = MainFrame(store)
    frame.images.clean(frame.looks.cover_images())
    frame.Show()
    app.MainLoop()


if __name__ == "__main__":
    main()
