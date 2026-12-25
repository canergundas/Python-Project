"""Sayfanın görünüşü: simgesi, kapağı, yazı tipi ve genişliği. Kendi tablosunda durur, Store değişmez."""
from dataclasses import astuple, dataclass


@dataclass
class Look:
    icon: str = ""       # emoji
    cover: str = ""      # "blue", iki renk arası geçiş "blue-purple" ya da görsel "image:3"
    font: str = ""       # "", "serif" ya da "mono"
    small: bool = False
    wide: bool = False


class LookStore:
    def __init__(self, db):
        self.db = db
        with db:
            db.execute("CREATE TABLE IF NOT EXISTS page_look (page_id INTEGER PRIMARY KEY REFERENCES page(id) "
                       "ON DELETE CASCADE, icon TEXT, cover TEXT, font TEXT, small INTEGER, wide INTEGER)")

    def load(self, page_id):
        row = self.db.execute("SELECT icon, cover, font, small, wide FROM page_look WHERE page_id = ?", (page_id,)).fetchone()
        return Look(*row[:3], bool(row[3]), bool(row[4])) if row else Look()

    def save(self, page_id, look):
        with self.db:
            self.db.execute("INSERT OR REPLACE INTO page_look VALUES (?, ?, ?, ?, ?, ?)", (page_id, *astuple(look)))

    def icons(self):
        return dict(self.db.execute("SELECT page_id, icon FROM page_look WHERE icon != ''"))

    def copy(self, source, target):
        """Çoğaltılan sayfanın ve iç sayfalarının görünüşü. İki sayfanın alt sayfaları aynı sıradadır."""
        self.save(target, self.load(source))
        children = "SELECT id FROM page WHERE parent_id = ? AND deleted = 0 ORDER BY pos, id"
        for old, new in zip(self.db.execute(children, (source,)).fetchall(), self.db.execute(children, (target,)).fetchall()):
            self.copy(old[0], new[0])
