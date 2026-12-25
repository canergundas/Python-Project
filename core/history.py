"""Sayfa sürümleri: sayfanın eski hâlleri veritabanında saklanır. Arayüzü bilmez."""
import json
from datetime import datetime, timedelta

from core.document import Block

MINUTES = 10    # iki sürüm arasında en az bu kadar süre geçer
LIMIT = 100     # sayfa başına en fazla sürüm

SCHEMA = """
CREATE TABLE IF NOT EXISTS version (
    id INTEGER PRIMARY KEY,
    page_id INTEGER NOT NULL REFERENCES page(id) ON DELETE CASCADE,
    saved_at TEXT NOT NULL,
    blocks TEXT NOT NULL
)
"""


def dump(blocks):
    return json.dumps([[b.type, b.text, b.checked, b.extra()] for b in blocks], ensure_ascii=False)


class History:
    def __init__(self, db):
        self.db = db
        with db:
            db.execute(SCHEMA)

    def add(self, page_id, blocks, now=None):
        """Son sürüm yeniyse bir şey yapmaz. Üstüne yazmaz: yoksa yanlışlıkla boşaltılan sayfa sağlam sürümü silerdi."""
        now = datetime.now() if now is None else now
        data = dump(blocks)
        with self.db:
            newest = self.db.execute(
                "SELECT blocks, saved_at FROM version WHERE page_id = ? ORDER BY id DESC LIMIT 1",
                (page_id,)).fetchone()
            if newest and newest[0] == data:
                return
            if newest and now - datetime.fromisoformat(newest[1]) < timedelta(minutes=MINUTES):
                return
            self.db.execute("INSERT INTO version (page_id, saved_at, blocks) VALUES (?, ?, ?)",
                            (page_id, now.isoformat(), data))
            self.db.execute(
                "DELETE FROM version WHERE page_id = ? AND id NOT IN "
                "(SELECT id FROM version WHERE page_id = ? ORDER BY id DESC LIMIT ?)",
                (page_id, page_id, LIMIT))

    def versions(self, page_id):
        """(id, kayıt zamanı) çiftleri, en yeni önce."""
        rows = self.db.execute("SELECT id, saved_at FROM version WHERE page_id = ? ORDER BY id DESC",
                               (page_id,)).fetchall()
        return [(row[0], datetime.fromisoformat(row[1])) for row in rows]

    def load(self, version_id):
        data = self.db.execute("SELECT blocks FROM version WHERE id = ?", (version_id,)).fetchone()[0]
        return [Block.load(*row) for row in json.loads(data)]
