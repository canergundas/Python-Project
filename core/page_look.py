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

    def copy(self, copies: dict[int, int]) -> None:
        """Gives duplicated pages the look of the originals; Store copies the icons.

        For Store.duplicate_page, which starts and ends the transaction.
        """
        self.db.executemany(
            "INSERT INTO page_look (page_id, cover, font, small, wide) "
            "SELECT ?, cover, font, small, wide FROM page_look WHERE page_id = ?",
            [(new, old) for old, new in copies.items()],
        )
