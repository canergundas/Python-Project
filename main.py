import argparse
import ctypes
import sqlite3
import sys
from pathlib import Path

import wx

if sys.platform == "win32":    # %125 gibi ölçeklerde yazı bulanık olmasın; ui/theme.py ölçeği okumadan önce söylenmeli
    ctypes.windll.shcore.SetProcessDpiAwareness(1)

from core.backup import daily_backup
from core.settings import Settings
from core.store import Store
from ui.main_frame import MainFrame


def default_db_path():
    folder = Path.home() / "NotionKlon"
    folder.mkdir(parents=True, exist_ok=True)
    return folder / "notlar.db"


def main():
    parser = argparse.ArgumentParser(description="Notion Klon")
    parser.add_argument("file", nargs="?", type=Path, help="notes file (.db) to open; made if it does not exist")
    db_path = parser.parse_args().file
    if db_path:
        db_path.parent.mkdir(parents=True, exist_ok=True)
    else:
        db_path = default_db_path()

    store = Store(str(db_path))
    try:
        daily_backup(store.db, db_path.with_name(db_path.stem + "-yedek"))
    except (OSError, sqlite3.Error):    # disk dolu olabilir; notlar yine açılsın
        pass
    app = wx.App()
    app.SetAppName("Notion Klon")
    # Windows'un çizdiği parçalar (kaydırma çubuğu, dosya penceresi) için; pencere kurulmadan önce olmalı
    light = Settings(store.db).get("theme", "dark") == "light"
    app.SetAppearance(app.Appearance.Light if light else app.Appearance.Dark)
    frame = MainFrame(store)
    frame.images.clean(frame.looks.cover_images())
    frame.Show()
    app.MainLoop()


if __name__ == "__main__":
    main()
