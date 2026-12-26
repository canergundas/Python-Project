"""Sayfanın görünüşü: kapağı, yazı tipi ve genişliği kendi tablosunda, simgesi Store'un page tablosunda durur."""
from dataclasses import dataclass


@dataclass
class Look:
    icon: str = ""       # emoji
    cover: str = ""      # "blue", iki renk arası geçiş "blue-purple" ya da "image:" ve görselin adı
    font: str = ""       # "", "serif" ya da "mono"
    small: bool = False
    wide: bool = False


class LookStore:
    def __init__(self, store):
        self.store, self.db = store, store.db
        with self.db:
            self.db.execute("CREATE TABLE IF NOT EXISTS page_look (page_id INTEGER PRIMARY KEY REFERENCES page(id) "
                            "ON DELETE CASCADE, cover TEXT, font TEXT, small INTEGER, wide INTEGER)")

    def load(self, page_id):
        icon = self.store.icons().get(page_id, "")
        row = self.db.execute("SELECT cover, font, small, wide FROM page_look WHERE page_id = ?", (page_id,)).fetchone()
        return Look(icon, row[0], row[1], bool(row[2]), bool(row[3])) if row else Look(icon)

    def save(self, page_id, look):
        self.store.set_icon(page_id, look.icon)
        with self.db:
            self.db.execute("INSERT OR REPLACE INTO page_look VALUES (?, ?, ?, ?, ?)",
                            (page_id, look.cover, look.font, look.small, look.wide))

    def cover_images(self):
        """Kapak olarak kullanılan görsellerin adları."""
        return [cover.removeprefix("image:")
                for (cover,) in self.db.execute("SELECT cover FROM page_look") if cover.startswith("image:")]

    def copy(self, source, target):
        """Çoğaltılan sayfanın ve iç sayfalarının görünüşü. İki sayfanın alt sayfaları aynı sıradadır."""
        self.save(target, self.load(source))
        children = "SELECT id FROM page WHERE parent_id = ? AND deleted = 0 ORDER BY pos, id"
        for old, new in zip(self.db.execute(children, (source,)).fetchall(), self.db.execute(children, (target,)).fetchall()):
            self.copy(old[0], new[0])
