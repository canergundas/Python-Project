import sys
from pathlib import Path

import wx

from core.store import Store
from ui.main_frame import MainFrame


def default_db_path():
    folder = Path.home() / "NotionKlon"
    folder.mkdir(parents=True, exist_ok=True)
    return folder / "notlar.db"


def main():
    if len(sys.argv) > 1:
        db_path = Path(sys.argv[1])
        db_path.parent.mkdir(parents=True, exist_ok=True)
    else:
        db_path = default_db_path()

    store = Store(str(db_path))
    app = wx.App()
    app.SetAppName("Notion Klon")
    app.SetAppearance(app.Appearance.Dark)    # menüler ve başlık çubuğu; pencere kurulmadan önce olmalı
    frame = MainFrame(store)
    frame.Show()
    app.MainLoop()


if __name__ == "__main__":
    main()
