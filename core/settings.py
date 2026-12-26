"""What the program remembers: theme, last page, open branches, sidebar width.

Knows nothing about the interface.
"""

import json
import sqlite3
from typing import Any


class Settings:
    def __init__(self, db: sqlite3.Connection) -> None:
        self.db = db
        with db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS setting (name TEXT PRIMARY KEY, value TEXT NOT NULL)"
            )

    def get(self, name: str, default: object) -> Any:
        row = self.db.execute("SELECT value FROM setting WHERE name = ?", (name,)).fetchone()
        return json.loads(row[0]) if row else default

    def set(self, name: str, value: object) -> None:
        with self.db:
            self.db.execute(
                "INSERT OR REPLACE INTO setting (name, value) VALUES (?, ?)",
                (name, json.dumps(value)),
            )
