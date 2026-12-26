"""Daily backups of the notes file. Knows nothing about the interface."""

import sqlite3
from datetime import date
from pathlib import Path

KEEP = 7  # number of backups to keep


def daily_backup(
    db: sqlite3.Connection, folder: str | Path, today: date | None = None
) -> Path | None:
    """Makes a backup the first time the program opens each day and deletes the oldest ones.

    Returns the path of the new backup, or None if today's backup already exists.
    """
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"notes-{(today or date.today()).isoformat()}.db"
    if path.exists():
        return None
    # A copy that was interrupted must not be mistaken for a backup
    unfinished = path.with_suffix(".partial")
    unfinished.unlink(missing_ok=True)
    copy = sqlite3.connect(unfinished)
    try:
        db.backup(copy)
    finally:
        copy.close()
    unfinished.replace(path)
    # The date is in the name, so sorting by name sorts by time
    for old in sorted(folder.glob("notes-????-??-??.db"))[:-KEEP]:
        old.unlink()
    return path
