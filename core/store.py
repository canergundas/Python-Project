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
        deleted   INTEGER NOT NULL DEFAULT 0,
        favorite  INTEGER NOT NULL DEFAULT 0
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS block (
        id      INTEGER PRIMARY KEY,
        page_id INTEGER NOT NULL REFERENCES page(id) ON DELETE CASCADE,
        type    TEXT    NOT NULL,
        text    TEXT    NOT NULL DEFAULT '',
        checked INTEGER NOT NULL DEFAULT 0,
        pos     INTEGER NOT NULL,
        extra   TEXT    NOT NULL DEFAULT '{}'
    )
    """,
)


class Store:
    def __init__(self, path):
        self.path = path
        self.db = sqlite3.connect(path, timeout=1)
        self.db.execute("PRAGMA foreign_keys = ON")
        self.db.create_function("fold", 1, fold)
        with self.db:
            for sql in SCHEMA:
                self.db.execute(sql)
            self._ensure_column("block", "extra", "TEXT NOT NULL DEFAULT '{}'")
            self._ensure_column("page", "favorite", "INTEGER NOT NULL DEFAULT 0")

    def _ensure_column(self, table, column, definition):
        cols = {
            row[1]
            for row in self.db.execute(f"PRAGMA table_info({table})").fetchall()
        }
        if column not in cols:
            self.db.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")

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

    def move_page(self, page_id, parent_id, before_id=None):
        cur = parent_id
        while cur is not None:
            if cur == page_id:
                raise ValueError("Sayfa kendi altına taşınamaz")
            row = self.db.execute(
                "SELECT parent_id FROM page WHERE id = ?",
                (cur,),
            ).fetchone()
            cur = row[0] if row else None

        if before_id is None:
            pos = self._next_pos(parent_id)
            with self.db:
                self.db.execute(
                    "UPDATE page SET parent_id = ?, pos = ? WHERE id = ?",
                    (parent_id, pos, page_id),
                )
            return

        siblings = [
            row[0]
            for row in self.db.execute(
                "SELECT id FROM page "
                "WHERE parent_id IS ? AND deleted = 0 AND id != ? "
                "ORDER BY pos, id",
                (parent_id, page_id),
            ).fetchall()
        ]
        if before_id in siblings:
            siblings.insert(siblings.index(before_id), page_id)
        else:
            siblings.append(page_id)

        with self.db:
            self.db.execute(
                "UPDATE page SET parent_id = ? WHERE id = ?",
                (parent_id, page_id),
            )
            for pos, pid in enumerate(siblings):
                self.db.execute(
                    "UPDATE page SET pos = ? WHERE id = ?",
                    (pos, pid),
                )

    def duplicate_page(self, page_id):
        row = self.db.execute(
            "SELECT parent_id, title, status FROM page WHERE id = ? AND deleted = 0",
            (page_id,),
        ).fetchone()
        if not row:
            raise ValueError("Sayfa bulunamadı")

        parent_id, title, status = row
        copy_title = f"{title} (kopya)" if title.strip() else ""
        root_pos = self._next_pos(parent_id)

        with self.db:
            return self._copy_subtree(page_id, parent_id, copy_title, status, root_pos)

    def _copy_subtree(self, source_id, target_parent_id, title, status, pos):
        cur = self.db.execute(
            "INSERT INTO page (parent_id, title, pos, status) VALUES (?, ?, ?, ?)",
            (target_parent_id, title, pos, status),
        )
        new_id = cur.lastrowid

        blocks = self.db.execute(
            "SELECT type, text, checked, pos, extra "
            "FROM block WHERE page_id = ? ORDER BY pos",
            (source_id,),
        ).fetchall()
        for b_type, b_text, b_checked, b_pos, b_extra in blocks:
            self.db.execute(
                "INSERT INTO block (page_id, type, text, checked, pos, extra) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (new_id, b_type, b_text, b_checked, b_pos, b_extra),
            )

        children = self.db.execute(
            "SELECT id, title, status "
            "FROM page WHERE parent_id = ? AND deleted = 0 "
            "ORDER BY pos, id",
            (source_id,),
        ).fetchall()
        for child_pos, (child_id, child_title, child_status) in enumerate(children):
            self._copy_subtree(child_id, new_id, child_title, child_status, child_pos)

        return new_id

    def page_path(self, page_id):
        path = []
        seen = set()
        cur = page_id
        while cur is not None and cur not in seen:
            seen.add(cur)
            row = self.db.execute(
                "SELECT id, parent_id, title FROM page WHERE id = ?",
                (cur,),
            ).fetchone()
            if not row:
                break
            path.append((row[0], row[2]))
            cur = row[1]
        path.reverse()
        return path

    def set_favorite(self, page_id, value):
        with self.db:
            self.db.execute(
                "UPDATE page SET favorite = ? WHERE id = ?",
                (int(bool(value)), page_id),
            )

    def is_favorite(self, page_id):
        row = self.db.execute(
            "SELECT favorite FROM page WHERE id = ?",
            (page_id,),
        ).fetchone()
        return bool(row and row[0])

    def favorites(self):
        return self.db.execute(
            "SELECT id, title "
            "FROM page "
            "WHERE deleted = 0 AND favorite = 1 "
            "ORDER BY pos, id"
        ).fetchall()

    def delete_page(self, page_id):
        with self.db:
            self.db.execute("DELETE FROM page WHERE id = ?", (page_id,))

    def load_blocks(self, page_id):
        rows = self.db.execute(
            "SELECT type, text, checked, extra "
            "FROM block "
            "WHERE page_id = ? "
            "ORDER BY pos",
            (page_id,),
        ).fetchall()
        return [Block.load(t, txt, chk, extra) for t, txt, chk, extra in rows]

    def save_blocks(self, page_id, blocks):
        with self.db:
            self.db.execute("DELETE FROM block WHERE page_id = ?", (page_id,))
            for pos, block in enumerate(blocks):
                self.db.execute(
                    "INSERT INTO block (page_id, type, text, checked, pos, extra) "
                    "VALUES (?, ?, ?, ?, ?, ?)",
                    (
                        page_id,
                        block.type,
                        block.text,
                        int(block.checked),
                        pos,
                        block.extra(),
                    ),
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

    def _descendants(self, page_id, deleted_filter=None):
        ids = []
        queue = [page_id]
        while queue:
            cur = queue.pop(0)
            if deleted_filter is None:
                rows = self.db.execute(
                    "SELECT id FROM page WHERE parent_id = ?",
                    (cur,),
                ).fetchall()
            else:
                rows = self.db.execute(
                    "SELECT id FROM page WHERE parent_id = ? AND deleted = ?",
                    (cur, deleted_filter),
                ).fetchall()
            children = [row[0] for row in rows]
            ids.extend(children)
            queue.extend(children)
        return ids

    def trash_page(self, page_id):
        children = self._descendants(page_id, deleted_filter=0)
        with self.db:
            self.db.execute("UPDATE page SET deleted = 1 WHERE id = ?", (page_id,))
            for pid in children:
                self.db.execute("UPDATE page SET deleted = 2 WHERE id = ?", (pid,))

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
            if not parent or parent[0] != 0:
                detach = True

        children = self._descendants(page_id, deleted_filter=2)
        pos = self._next_pos(None) if detach else None
        with self.db:
            if detach:
                self.db.execute(
                    "UPDATE page SET parent_id = NULL, pos = ? WHERE id = ?",
                    (pos, page_id),
                )
            self.db.execute("UPDATE page SET deleted = 0 WHERE id = ?", (page_id,))
            for pid in children:
                self.db.execute("UPDATE page SET deleted = 0 WHERE id = ?", (pid,))

    def trashed_pages(self):
        return self.db.execute(
            "SELECT id, parent_id, title "
            "FROM page "
            "WHERE deleted != 0 "
            "ORDER BY id"
        ).fetchall()

    def close(self):
        self.db.close()
