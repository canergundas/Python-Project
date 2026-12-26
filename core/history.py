"""Page versions: old states of a page are kept in the database.

Knows nothing about the interface.
"""

import json
import sqlite3
from datetime import datetime, timedelta

from core.document import Block

MINUTES = 10  # at least this much time passes between two versions
LIMIT = 100  # the most versions kept for a page

SCHEMA = """
CREATE TABLE IF NOT EXISTS version (
    id INTEGER PRIMARY KEY,
    page_id INTEGER NOT NULL REFERENCES page(id) ON DELETE CASCADE,
    saved_at TEXT NOT NULL,
    blocks TEXT NOT NULL
)
"""


def dump(blocks: list[Block]) -> str:
    return json.dumps([[b.type, b.text, b.checked, b.extra()] for b in blocks], ensure_ascii=False)


class History:
    def __init__(self, db: sqlite3.Connection) -> None:
        self.db = db
        with db:
            db.execute(SCHEMA)

    def add(self, page_id: int, blocks: list[Block], now: datetime | None = None) -> None:
        """Does nothing if the last version is recent.

        It never overwrites that version: a page emptied by accident would replace the good one.
        """
        now = datetime.now() if now is None else now
        data = dump(blocks)
        with self.db:
            newest = self.db.execute(
                "SELECT blocks, saved_at FROM version WHERE page_id = ? ORDER BY id DESC LIMIT 1",
                (page_id,),
            ).fetchone()
            if newest and newest[0] == data:
                return
            if newest and now - datetime.fromisoformat(newest[1]) < timedelta(minutes=MINUTES):
                return
            self.db.execute(
                "INSERT INTO version (page_id, saved_at, blocks) VALUES (?, ?, ?)",
                (page_id, now.isoformat(), data),
            )
            self.db.execute(
                "DELETE FROM version WHERE page_id = ? AND id NOT IN "
                "(SELECT id FROM version WHERE page_id = ? ORDER BY id DESC LIMIT ?)",
                (page_id, page_id, LIMIT),
            )

    def versions(self, page_id: int) -> list[tuple[int, datetime]]:
        """(id, time saved) pairs, newest first."""
        rows = self.db.execute(
            "SELECT id, saved_at FROM version WHERE page_id = ? ORDER BY id DESC", (page_id,)
        ).fetchall()
        return [(row[0], datetime.fromisoformat(row[1])) for row in rows]

    def load(self, version_id: int) -> list[Block]:
        data = self.db.execute(
            "SELECT blocks FROM version WHERE id = ?", (version_id,)
        ).fetchone()[0]
        return [Block.load(*row) for row in json.loads(data)]
