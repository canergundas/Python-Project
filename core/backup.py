"""Not dosyasının günlük yedekleri. Arayüzü bilmez."""
import os
import sqlite3
from datetime import date
from pathlib import Path

KEEP = 7    # saklanan yedek sayısı


def daily_backup(db, folder, today=None):
    """Günün ilk açılışında yedek alır, en eskileri siler. Yeni yedeğin yolunu, bugünkü zaten varsa None döndürür."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"notlar-{(today or date.today()).isoformat()}.db"
    if path.exists():
        return None
    unfinished = path.with_suffix(".yarim")    # yarıda kesilen kopya yedek sanılmasın
    unfinished.unlink(missing_ok=True)
    copy = sqlite3.connect(unfinished)
    try:
        db.backup(copy)
    finally:
        copy.close()
    os.replace(unfinished, path)
    for old in sorted(folder.glob("notlar-????-??-??.db"))[:-KEEP]:    # ad tarihle başladığı için sıra zaman sırasıdır
        old.unlink()
    return path
