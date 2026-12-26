"""The images on pages.

They are inside the notes file, so moving or backing up the file does not lose them.
"""

import hashlib
import json
import re
import sqlite3
from collections.abc import Iterable

LIMIT = 10 * 1024 * 1024  # the largest size of an image, in bytes
# The first bytes of a file show its type; the extension cannot be trusted
SIGNATURES = (
    (b"\x89PNG\r\n\x1a\n", ".png"),
    (b"\xff\xd8\xff", ".jpg"),
    (b"GIF8", ".gif"),
    (b"BM", ".bmp"),
)
NAME = r"[0-9a-f]{64}\.\w+"


class Images:
    def __init__(self, db: sqlite3.Connection) -> None:
        self.db = db
        with db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS image (name TEXT PRIMARY KEY, data BLOB NOT NULL)"
            )

    def add(self, data: bytes) -> str:
        """Stores the content of a file and returns its name.

        ValueError if it is not an image or is too large.
        """
        suffix = next((suffix for start, suffix in SIGNATURES if data.startswith(start)), None)
        if not suffix:
            raise ValueError("This file is not an image. Choose a PNG, JPG, GIF or BMP file.")
        if len(data) > LIMIT:
            raise ValueError(f"An image can be at most {LIMIT // 1024 // 1024} MB.")
        # The name comes from the content, so the same image is stored once
        name = hashlib.sha256(data).hexdigest() + suffix
        with self.db:
            self.db.execute("INSERT OR IGNORE INTO image (name, data) VALUES (?, ?)", (name, data))
        return name

    def load(self, name: str) -> bytes | None:
        """The content of the image; None if there is none."""
        row = self.db.execute("SELECT data FROM image WHERE name = ?", (name,)).fetchone()
        return row[0] if row else None

    def covers(self, page_id: int) -> dict[int, str]:
        """The first image of each subpage, for the gallery cards: {page id: image name}."""
        rows = self.db.execute(
            "SELECT page.id, block.extra FROM page JOIN block ON block.page_id = page.id "
            "WHERE page.parent_id = ? AND page.deleted = 0 AND block.type = 'image' "
            "ORDER BY block.pos DESC",
            (page_id,),
        )
        # Read from last to first, so the one written last is the first image
        return {page_id: json.loads(extra)["image"] for page_id, extra in rows}

    def clean(self, kept: Iterable[str] = ()) -> None:
        """Deletes the images that are not on any page or in any old version.

        kept: names that must not be deleted (page covers). Call it only at startup: while the
        program runs, Ctrl+Z can bring a deleted image back. History must have been created before.
        """
        used = set(kept)
        for sql in ("SELECT extra FROM block WHERE type = 'image'", "SELECT blocks FROM version"):
            for (text,) in self.db.execute(sql):
                used.update(re.findall(NAME, text))
        names = [name for (name,) in self.db.execute("SELECT name FROM image")]
        with self.db:
            self.db.executemany(
                "DELETE FROM image WHERE name = ?", [(name,) for name in names if name not in used]
            )
