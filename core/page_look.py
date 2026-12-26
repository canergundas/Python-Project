"""How a page looks.

Its cover, font and width are in their own table, its icon is in Store's page table.
"""

from dataclasses import dataclass

from core.store import Store


@dataclass
class Look:
    icon: str = ""  # emoji
    cover: str = ""  # "blue", a gradient "blue-purple", or "image:" and the name of the image
    font: str = ""  # "", "serif" or "mono"
    small: bool = False
    wide: bool = False


class LookStore:
    def __init__(self, store: Store) -> None:
        self.store, self.db = store, store.db
        with self.db:
            self.db.execute(
                "CREATE TABLE IF NOT EXISTS page_look ("
                "page_id INTEGER PRIMARY KEY REFERENCES page(id) ON DELETE CASCADE, "
                "cover TEXT, font TEXT, small INTEGER, wide INTEGER)"
            )

    def load(self, page_id: int) -> Look:
        icon = self.store.icons().get(page_id, "")
        row = self.db.execute(
            "SELECT cover, font, small, wide FROM page_look WHERE page_id = ?", (page_id,)
        ).fetchone()
        return Look(icon, row[0], row[1], bool(row[2]), bool(row[3])) if row else Look(icon)

    def save(self, page_id: int, look: Look) -> None:
        self.store.set_icon(page_id, look.icon)
        with self.db:
            self.db.execute(
                "INSERT OR REPLACE INTO page_look VALUES (?, ?, ?, ?, ?)",
                (page_id, look.cover, look.font, look.small, look.wide),
            )

    def cover_images(self) -> list[str]:
        """The names of the images used as covers."""
        return [
            cover.removeprefix("image:")
            for (cover,) in self.db.execute("SELECT cover FROM page_look")
            if cover.startswith("image:")
        ]

    def copy(self, source: int, target: int) -> None:
        """The look of a duplicated page and its subpages.

        The subpages of both are in the same order.
        """
        self.save(target, self.load(source))
        children = "SELECT id FROM page WHERE parent_id = ? AND deleted = 0 ORDER BY pos, id"
        for old, new in zip(
            self.db.execute(children, (source,)).fetchall(),
            self.db.execute(children, (target,)).fetchall(),
        ):
            self.copy(old[0], new[0])
