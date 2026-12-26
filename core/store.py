import json
import sqlite3
from collections import deque
from collections.abc import Callable
from datetime import datetime

from core.document import Block
from core.links import fold

StoreError = sqlite3.Error
# Increase this when an older program can no longer read the file
FILE_VERSION = 1
SNIPPET = 40  # letters shown on each side of the word found in a search


SCHEMA = (
    """
    CREATE TABLE IF NOT EXISTS page (
        id        INTEGER PRIMARY KEY,
        parent_id INTEGER REFERENCES page(id) ON DELETE CASCADE,
        title     TEXT    NOT NULL DEFAULT '',
        pos       INTEGER NOT NULL DEFAULT 0,
        status    TEXT,
        deleted   INTEGER NOT NULL DEFAULT 0,
        favorite  INTEGER NOT NULL DEFAULT 0,
        icon      TEXT    NOT NULL DEFAULT '',
        edited    TEXT    NOT NULL DEFAULT '',
        opened    TEXT    NOT NULL DEFAULT ''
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
    # So that finding a page's blocks and subpages does not scan the whole table
    "CREATE INDEX IF NOT EXISTS block_page ON block (page_id)",
    "CREATE INDEX IF NOT EXISTS page_parent ON page (parent_id)",
)


def now() -> str:
    return datetime.now().isoformat()


def snippet(text: str, query: str) -> str:
    """The part of the text around the searched word. query must have gone through fold."""
    text = " ".join(text.split())
    place = max(fold(text).find(query), 0)
    start, end = max(place - SNIPPET, 0), place + len(query) + SNIPPET
    return "…" * (start > 0) + text[start:end] + "…" * (end < len(text))


class NewerFileError(Exception):
    """The notes file was saved by a newer version of the program."""


class Store:
    def __init__(self, path: str) -> None:
        """NewerFileError if this program is too old for the file; the file is not changed."""
        self.path = path
        self.db = sqlite3.connect(path, timeout=1)
        try:
            self._prepare_file()
        except BaseException:
            self.db.close()
            raise

    def _prepare_file(self) -> None:
        version = self.db.execute("PRAGMA user_version").fetchone()[0]
        if version > FILE_VERSION:
            raise NewerFileError("These notes were saved by a newer version of the program.")
        self.db.execute("PRAGMA foreign_keys = ON")
        self.db.create_function("fold", 1, fold)
        with self.db:
            for sql in SCHEMA:
                self.db.execute(sql)
            self._ensure_column("block", "extra", "TEXT NOT NULL DEFAULT '{}'")
            self._ensure_column("page", "favorite", "INTEGER NOT NULL DEFAULT 0")
            for column in ("icon", "edited", "opened"):
                self._ensure_column("page", column, "TEXT NOT NULL DEFAULT ''")
            if version < FILE_VERSION:
                self.db.execute(f"PRAGMA user_version = {FILE_VERSION}")

    def _ensure_column(self, table: str, column: str, definition: str) -> None:
        cols = {row[1] for row in self.db.execute(f"PRAGMA table_info({table})").fetchall()}
        if column not in cols:
            self.db.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")

    def _next_pos(self, parent_id: int | None) -> int:
        row = self.db.execute(
            "SELECT COALESCE(MAX(pos), -1) + 1 FROM page WHERE parent_id IS ?",
            (parent_id,),
        ).fetchone()
        return row[0]

    def pages(self) -> list[tuple]:
        return self.db.execute(
            "SELECT id, parent_id, title, status FROM page WHERE deleted = 0 ORDER BY pos, id"
        ).fetchall()

    def add_page(self, parent_id: int | None, title: str) -> int:
        pos = self._next_pos(parent_id)
        with self.db:
            cur = self.db.execute(
                "INSERT INTO page (parent_id, title, pos, edited) VALUES (?, ?, ?, ?)",
                (parent_id, title, pos, now()),
            )
            return cur.lastrowid

    def rename_page(self, page_id: int, title: str) -> None:
        with self.db:
            self.db.execute(
                "UPDATE page SET title = ?, edited = ? WHERE id = ? AND title != ?",
                (title, now(), page_id, title),
            )

    def move_page(self, page_id: int, parent_id: int | None, before_id: int | None = None) -> None:
        cur = parent_id
        while cur is not None:
            if cur == page_id:
                raise ValueError("A page cannot be moved below itself")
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

        siblings = [sibling for sibling in self._subpages(parent_id) if sibling != page_id]
        if before_id in siblings:
            siblings.insert(siblings.index(before_id), page_id)
        else:
            siblings.append(page_id)

        with self.db:
            self.db.execute(
                "UPDATE page SET parent_id = ? WHERE id = ?",
                (parent_id, page_id),
            )
            self._set_order(siblings)

    def _subpages(self, parent_id: int | None) -> list[int]:
        rows = self.db.execute(
            "SELECT id FROM page WHERE parent_id IS ? AND deleted = 0 ORDER BY pos, id",
            (parent_id,),
        )
        return [page_id for (page_id,) in rows]

    def _set_order(self, page_ids: list[int]) -> None:
        self.db.executemany("UPDATE page SET pos = ? WHERE id = ?", enumerate(page_ids))

    def duplicate_page(self, page_id: int, *copy_more: Callable[[dict[int, int]], None]) -> int:
        """Copies the page and its subpages, and puts the copy right below the original.

        copy_more: functions that copy what other classes keep about the pages. They get
        {old page id: id of its copy} and run in the same transaction, so that a failure leaves
        no half copy.
        """
        row = self.db.execute(
            "SELECT parent_id, title, status FROM page WHERE id = ? AND deleted = 0",
            (page_id,),
        ).fetchone()
        if not row:
            raise ValueError("Page not found")

        parent_id, title, status = row
        copy_title = f"{title} (copy)" if title.strip() else ""
        siblings = self._subpages(parent_id)

        copies: dict[int, int] = {}  # old page id -> id of its copy
        with self.db:
            self._copy_subtree(page_id, parent_id, copy_title, status, 0, copies)
            self._relink(copies)
            siblings.insert(siblings.index(page_id) + 1, copies[page_id])
            self._set_order(siblings)
            for copy in copy_more:
                copy(copies)
        return copies[page_id]

    def _relink(self, copies: dict[int, int]) -> None:
        """Points links in a copy to the copy of their target, if it was copied too."""
        for new_id in copies.values():
            links = self.db.execute(
                "SELECT id, extra FROM block WHERE page_id = ? AND type = 'page'",
                (new_id,),
            ).fetchall()
            for block_id, text in links:
                extra = json.loads(text)
                if extra["page"] in copies:
                    extra["page"] = copies[extra["page"]]
                    self.db.execute(
                        "UPDATE block SET extra = ? WHERE id = ?",
                        (json.dumps(extra), block_id),
                    )

    def _copy_subtree(
        self,
        source_id: int,
        target_parent_id: int | None,
        title: str,
        status: str | None,
        pos: int,
        copies: dict[int, int],
    ) -> None:
        cur = self.db.execute(
            "INSERT INTO page (parent_id, title, pos, status, edited, icon) "
            "VALUES (?, ?, ?, ?, ?, (SELECT icon FROM page WHERE id = ?))",
            (target_parent_id, title, pos, status, now(), source_id),
        )
        new_id = copies[source_id] = cur.lastrowid

        blocks = self.db.execute(
            "SELECT type, text, checked, pos, extra FROM block WHERE page_id = ? ORDER BY pos",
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
            self._copy_subtree(child_id, new_id, child_title, child_status, child_pos, copies)

    def page_path(self, page_id: int) -> list[tuple[int, str]]:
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

    def set_favorite(self, page_id: int, value: bool) -> None:
        with self.db:
            self.db.execute(
                "UPDATE page SET favorite = ? WHERE id = ?",
                (int(bool(value)), page_id),
            )

    def is_favorite(self, page_id: int) -> bool:
        row = self.db.execute(
            "SELECT favorite FROM page WHERE id = ?",
            (page_id,),
        ).fetchone()
        return bool(row and row[0])

    def favorites(self) -> list[tuple[int, str]]:
        return self.db.execute(
            "SELECT id, title FROM page WHERE deleted = 0 AND favorite = 1 ORDER BY pos, id"
        ).fetchall()

    def set_icon(self, page_id: int, icon: str) -> None:
        """icon: a single emoji; an empty text removes the icon."""
        with self.db:
            self.db.execute("UPDATE page SET icon = ? WHERE id = ?", (icon, page_id))

    def icons(self) -> dict[int, str]:
        """The pages that have an icon: {id: emoji}."""
        return dict(self.db.execute("SELECT id, icon FROM page WHERE icon != ''"))

    def mark_opened(self, page_id: int) -> None:
        with self.db:
            self.db.execute("UPDATE page SET opened = ? WHERE id = ?", (now(), page_id))

    def recent(self, limit: int = 10) -> list[tuple[int, str]]:
        """Recently opened pages, newest first: list of (id, title).

        Remembered after the program closes.
        """
        return self.db.execute(
            "SELECT id, title FROM page WHERE deleted = 0 AND opened != '' "
            "ORDER BY opened DESC LIMIT ?",
            (limit,),
        ).fetchall()

    def delete_page(self, page_id: int) -> None:
        with self.db:
            self.db.execute("DELETE FROM page WHERE id = ?", (page_id,))

    def load_blocks(self, page_id: int) -> list[Block]:
        rows = self.db.execute(
            "SELECT type, text, checked, extra FROM block WHERE page_id = ? ORDER BY pos",
            (page_id,),
        ).fetchall()
        return [Block.load(t, txt, chk, extra) for t, txt, chk, extra in rows]

    def save_blocks(self, page_id: int, blocks: list[Block]) -> None:
        with self.db:
            self.db.execute("UPDATE page SET edited = ? WHERE id = ?", (now(), page_id))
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

    def search(self, text: str) -> list[tuple[int, str]]:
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

    def find(self, text: str) -> list[tuple[int, str, str, str]]:
        """The Ctrl+K search: list of (id, title, line found, time edited).

        Matches in the title come first, then the most recently edited. The line is empty if only
        the title matches.
        """
        query = fold(text.strip())
        if not query:
            return []
        rows = self.db.execute(
            "SELECT id, title, edited, "
            "  (SELECT text FROM block WHERE page_id = page.id AND instr(fold(text), ?) > 0 "
            "   ORDER BY pos LIMIT 1) AS line "
            "FROM page "
            "WHERE deleted = 0 AND (instr(fold(title), ?) > 0 OR line IS NOT NULL) "
            "ORDER BY instr(fold(title), ?) = 0, edited DESC, id",
            (query, query, query),
        ).fetchall()
        return [
            (page_id, title, snippet(line, query) if line else "", edited)
            for page_id, title, edited, line in rows
        ]

    def set_status(self, page_id: int, status: str | None) -> None:
        with self.db:
            self.db.execute(
                "UPDATE page SET status = ? WHERE id = ?",
                (status, page_id),
            )

    def _descendants(self, page_id: int, deleted_filter: int | None = None) -> list[int]:
        ids = []
        queue = deque([page_id])
        while queue:
            cur = queue.popleft()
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

    def trash_page(self, page_id: int) -> None:
        children = self._descendants(page_id, deleted_filter=0)
        with self.db:
            self.db.execute("UPDATE page SET deleted = 1 WHERE id = ?", (page_id,))
            for pid in children:
                self.db.execute("UPDATE page SET deleted = 2 WHERE id = ?", (pid,))

    def restore_page(self, page_id: int) -> None:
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

    def trashed_pages(self) -> list[tuple]:
        return self.db.execute(
            "SELECT id, parent_id, title FROM page WHERE deleted != 0 ORDER BY id"
        ).fetchall()

    def close(self) -> None:
        self.db.close()
