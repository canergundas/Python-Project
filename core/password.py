"""Per-page password locks for the application. Uses only the Python standard library."""

import base64
import hashlib
import hmac
import secrets

from core.store import Store

ITERATIONS = 100_000
SALT_BYTES = 16

# Not "page_lock": an earlier, unmerged version of this feature made a table with that name and
# other columns. CREATE TABLE IF NOT EXISTS would keep that table and our queries would fail.

SCHEMA = """
CREATE TABLE IF NOT EXISTS page_password (
    page_id    INTEGER PRIMARY KEY REFERENCES page(id) ON DELETE CASCADE,
    salt       TEXT    NOT NULL,
    digest     TEXT    NOT NULL,
    iterations INTEGER NOT NULL
)
"""


def hash_password(password: str, salt: bytes, iterations: int = ITERATIONS) -> bytes:
    """Derives a 32-byte PBKDF2-HMAC-SHA256 digest from a password and salt."""
    return hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations, dklen=32)


class PasswordStore:
    """Manages page password hashes and which pages are unlocked for the current session."""

    def __init__(self, store: Store, iterations: int = ITERATIONS) -> None:
        self.store = store
        self.db = store.db
        self.iterations = iterations
        self._unlocked: set[int] = set()  # kept only in memory for this session
        with self.db:
            self.db.execute(SCHEMA)

    def protected_ids(self) -> set[int]:
        rows = self.db.execute("SELECT page_id FROM page_password").fetchall()
        return {row[0] for row in rows}

    def unlocked_ids(self) -> set[int]:
        return self._unlocked & self.protected_ids()

    def locked_ids(self) -> set[int]:
        return self.protected_ids() - self._unlocked

    def is_protected(self, page_id: int | None) -> bool:
        if page_id is None:
            return False
        row = self.db.execute(
            "SELECT 1 FROM page_password WHERE page_id = ?",
            (page_id,),
        ).fetchone()
        return row is not None

    def is_unlocked(self, page_id: int | None) -> bool:
        return page_id in self._unlocked and self.is_protected(page_id)

    def is_locked(self, page_id: int | None) -> bool:
        return self.is_protected(page_id) and page_id not in self._unlocked

    def _ancestors(self, page_id: int) -> list[int]:
        """Returns page ids from the top-level page down to page_id."""
        path: list[int] = []
        seen: set[int] = set()
        current: int | None = page_id
        while current is not None and current not in seen:
            seen.add(current)
            path.append(current)
            row = self.db.execute(
                "SELECT parent_id FROM page WHERE id = ?",
                (current,),
            ).fetchone()
            current = row[0] if row else None
        path.reverse()
        return path

    def locked_ancestor(self, page_id: int | None) -> int | None:
        """Top-most locked page among page_id and its parents, or None."""
        if page_id is None:
            return None
        locked = self.locked_ids()
        if not locked:
            return None
        for ancestor_id in self._ancestors(page_id):
            if ancestor_id in locked:
                return ancestor_id
        return None

    def protected_ancestor(self, page_id: int | None) -> int | None:
        """Nearest password-protected page among page_id and its parents, or None."""
        if page_id is None:
            return None
        protected = self.protected_ids()
        if not protected:
            return None
        for ancestor_id in reversed(self._ancestors(page_id)):
            if ancestor_id in protected:
                return ancestor_id
        return None

    def has_locked_in_subtree(self, page_id: int) -> bool:
        """True if page_id, any parent, or any active subpage is locked."""
        if self.locked_ancestor(page_id) is not None:
            return True
        locked = self.locked_ids()
        if not locked:
            return False
        descendants = self.store._descendants(page_id, deleted_filter=0)
        return any(child_id in locked for child_id in descendants)

    def verify(self, page_id: int, password: str) -> bool:
        """True if password matches the stored hash for page_id."""
        row = self.db.execute(
            "SELECT salt, digest, iterations FROM page_password WHERE page_id = ?",
            (page_id,),
        ).fetchone()
        if not row:
            return False
        salt = base64.b64decode(row[0])
        stored = base64.b64decode(row[1])
        candidate = hash_password(password, salt, row[2])
        return hmac.compare_digest(candidate, stored)

    def unlock(self, page_id: int, password: str) -> bool:
        if not self.verify(page_id, password):
            return False
        self._unlocked.add(page_id)
        return True

    def lock(self, page_id: int) -> None:
        self._unlocked.discard(page_id)

    def lock_all(self) -> None:
        self._unlocked.clear()

    def set_password(self, page_id: int, password: str) -> None:
        """Sets a password on page_id and locks it immediately."""
        if not password:
            raise ValueError("Password cannot be empty.")
        if self.is_protected(page_id):
            raise ValueError("This page already has a password.")
        salt = secrets.token_bytes(SALT_BYTES)
        digest = hash_password(password, salt, self.iterations)
        with self.db:
            self.db.execute(
                "INSERT INTO page_password (page_id, salt, digest, iterations) "
                "VALUES (?, ?, ?, ?)",
                (
                    page_id,
                    base64.b64encode(salt).decode("ascii"),
                    base64.b64encode(digest).decode("ascii"),
                    self.iterations,
                ),
            )
        self._unlocked.discard(page_id)

    def change_password(self, page_id: int, old_password: str, new_password: str) -> None:
        """Verifies old_password and replaces the stored hash with new_password."""
        if not new_password:
            raise ValueError("New password cannot be empty.")
        if not self.verify(page_id, old_password):
            raise ValueError("Current password is incorrect.")
        salt = secrets.token_bytes(SALT_BYTES)
        digest = hash_password(new_password, salt, self.iterations)
        with self.db:
            self.db.execute(
                "UPDATE page_password SET salt = ?, digest = ?, iterations = ? WHERE page_id = ?",
                (
                    base64.b64encode(salt).decode("ascii"),
                    base64.b64encode(digest).decode("ascii"),
                    self.iterations,
                    page_id,
                ),
            )

    def remove_password(self, page_id: int, password: str) -> None:
        """Verifies password and removes the lock from page_id."""
        if not self.verify(page_id, password):
            raise ValueError("Password is incorrect.")
        with self.db:
            self.db.execute("DELETE FROM page_password WHERE page_id = ?", (page_id,))
        self._unlocked.discard(page_id)

    def copy(self, copies: dict[int, int]) -> None:
        """Copies password locks onto duplicated pages inside Store.duplicate_page's transaction.

        Do not start a new transaction here; duplicate_page owns it.
        """
        self.db.executemany(
            "INSERT INTO page_password (page_id, salt, digest, iterations) "
            "SELECT ?, salt, digest, iterations FROM page_password WHERE page_id = ?",
            [(new_id, old_id) for old_id, new_id in copies.items()],
        )
        for old_id, new_id in copies.items():
            if old_id in self._unlocked:
                self._unlocked.add(new_id)
