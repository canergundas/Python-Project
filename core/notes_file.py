"""Where the notes are kept. Knows nothing about the interface."""

from pathlib import Path


def default_notes_file(home: Path) -> Path:
    """Returns the notes file to open when the user does not name one.

    The program used to have a Turkish name. Notes written by that version stay where they are
    and still open, unless there is a file with the new name.
    """
    new = home / "NotionClone" / "notes.db"
    old = home / "NotionKlon" / "notlar.db"
    return old if old.exists() and not new.exists() else new
