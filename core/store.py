import sqlite3

from core.document import Block


StoreError = sqlite3.Error


def fold(text):
    return (
        text.replace("İ", "i")
        .replace("I", "i")
        .replace("ı", "i")
        .lower()
    )


SCHEMA = (
    """
    CREATE TABLE IF NOT EXISTS page (
        id        INTEGER PRIMARY KEY,
        parent_id INTEGER REFERENCES page(id) ON DELETE CASCADE,
        title     TEXT    NOT NULL DEFAULT '',
        pos       INTEGER NOT NULL DEFAULT 0,
        status    TEXT,
        deleted   INTEGER NOT NULL DEFAULT 0
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS block (
        id      INTEGER PRIMARY KEY,
        page_id INTEGER NOT NULL REFERENCES page(id) ON DELETE CASCADE,
        type    TEXT    NOT NULL,
        text    TEXT    NOT NULL DEFAULT '',
        checked INTEGER NOT NULL DEFAULT 0,
        pos     INTEGER NOT NULL
    )
    """,
)


class Store:
    def __init__(self, path):
        self.db = sqlite3.connect(path, timeout=1)
        self.db.execute("PRAGMA foreign_keys = ON")
        self.db.create_function("fold", 1, fold)
        with self.db:
            for sql in SCHEMA:
                self.db.execute(sql)

    def _next_pos(self, parent_id):
        row = self.db.execute(
            "SELECT COALESCE(MAX(pos), -1) + 1 FROM page WHERE parent_id IS ?",
            (parent_id,),
        ).fetchone()
        return row[0]

    def pages(self):
        return self.db.execute(
            "SELECT id, parent_id, title, status "
            "FROM page "
            "WHERE deleted = 0 "
            "ORDER BY pos, id"
        ).fetchall()

    def add_page(self, parent_id, title):
        pos = self._next_pos(parent_id)
        with self.db:
            cur = self.db.execute(
                "INSERT INTO page (parent_id, title, pos) VALUES (?, ?, ?)",
                (parent_id, title, pos),
            )
            return cur.lastrowid

    def rename_page(self, page_id, title):
        with self.db:
            self.db.execute(
                "UPDATE page SET title = ? WHERE id = ?",
                (title, page_id),
            )

    def move_page(self, page_id, parent_id):
        cur = parent_id
        while cur is not None:
            if cur == page_id:
                raise ValueError("Sayfa kendi altına taşınamaz")
            row = self.db.execute(
                "SELECT parent_id FROM page WHERE id = ?",
                (cur,),
            ).fetchone()
            cur = row[0] if row else None

        pos = self._next_pos(parent_id)
        with self.db:
            self.db.execute(
                "UPDATE page SET parent_id = ?, pos = ? WHERE id = ?",
                (parent_id, pos, page_id),
            )

    def delete_page(self, page_id):
        with self.db:
            self.db.execute("DELETE FROM page WHERE id = ?", (page_id,))

    def load_blocks(self, page_id):
        rows = self.db.execute(
            "SELECT type, text, checked "
            "FROM block "
            "WHERE page_id = ? "
            "ORDER BY pos",
            (page_id,),
        ).fetchall()
        return [Block(type=t, text=txt, checked=bool(chk)) for t, txt, chk in rows]

    def save_blocks(self, page_id, blocks):
        with self.db:
            self.db.execute("DELETE FROM block WHERE page_id = ?", (page_id,))
            for pos, block in enumerate(blocks):
                self.db.execute(
                    "INSERT INTO block (page_id, type, text, checked, pos) "
                    "VALUES (?, ?, ?, ?, ?)",
                    (page_id, block.type, block.text, int(block.checked), pos),
                )

    def search(self, text):
        query = fold(text.strip())
        if not query:
            return []
        return self.db.execute(
            "SELECT DISTINCT p.id, p.title "
            "FROM page p "
            "LEFT JOIN block b ON b.page_id = p.id "
            "WHERE p.deleted = 0 "
            "  AND (instr(fold(p.title), ?) > 0 "
            "       OR instr(fold(coalesce(b.text, '')), ?) > 0) "
            "ORDER BY p.pos, p.id",
            (query, query),
        ).fetchall()

    def set_status(self, page_id, status):
        with self.db:
            self.db.execute(
                "UPDATE page SET status = ? WHERE id = ?",
                (status, page_id),
            )

    def _subtree_ids(self, page_id):
        ids = [page_id]
        queue = [page_id]
        while queue:
            cur = queue.pop(0)
            children = [
                row[0]
                for row in self.db.execute(
                    "SELECT id FROM page WHERE parent_id = ?",
                    (cur,),
                ).fetchall()
            ]
            ids.extend(children)
            queue.extend(children)
        return ids

    def trash_page(self, page_id):
        ids = self._subtree_ids(page_id)
        with self.db:
            for pid in ids:
                self.db.execute("UPDATE page SET deleted = 1 WHERE id = ?", (pid,))

    def restore_page(self, page_id):
        row = self.db.execute(
            "SELECT parent_id FROM page WHERE id = ?",
            (page_id,),
        ).fetchone()
        if not row:
            return

        parent_id = row[0]
        detach = False
        if parent_id is not None:
            parent = self.db.execute(
                "SELECT deleted FROM page WHERE id = ?",
                (parent_id,),
            ).fetchone()
            if not parent or parent[0] == 1:
                detach = True

        ids = self._subtree_ids(page_id)
        pos = self._next_pos(None) if detach else None
        with self.db:
            if detach:
                self.db.execute(
                    "UPDATE page SET parent_id = NULL, pos = ? WHERE id = ?",
                    (pos, page_id),
                )
            for pid in ids:
                self.db.execute("UPDATE page SET deleted = 0 WHERE id = ?", (pid,))

    def trashed_pages(self):
        return self.db.execute(
            "SELECT id, parent_id, title "
            "FROM page "
            "WHERE deleted = 1 "
            "ORDER BY id"
        ).fetchall()

    def close(self):
        self.db.close()
