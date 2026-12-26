"""Daily backups of the notes file. Knows nothing about the interface."""
import os
import sqlite3
from datetime import date
from pathlib import Path

KEEP = 7    # number of backups to keep


def daily_backup(db, folder, today=None):
    """Makes a backup the first time the program opens each day and deletes the oldest ones.

    Returns the path of the new backup, or None if today's backup already exists.
    """
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"notes-{(today or date.today()).isoformat()}.db"
    if path.exists():
        return None
    unfinished = path.with_suffix(".partial")    # a copy that was interrupted must not be mistaken for a backup
    unfinished.unlink(missing_ok=True)
    copy = sqlite3.connect(unfinished)
    try:
        db.backup(copy)
    finally:
        copy.close()
    os.replace(unfinished, path)
    for old in sorted(folder.glob("notes-????-??-??.db"))[:-KEEP]:    # the date is in the name, so sorting by name sorts by time
        old.unlink()
    return path
