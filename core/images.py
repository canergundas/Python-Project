"""Sayfalardaki görseller. Not dosyasının içinde dururlar; dosya taşınınca ya da yedeklenince kaybolmazlar."""
import hashlib
import json
import re

LIMIT = 10 * 1024 * 1024    # bir görselin en büyük boyu, bayt
# Dosyanın ilk baytları türünü gösterir; uzantıya güvenilmez
SIGNATURES = ((b"\x89PNG\r\n\x1a\n", ".png"), (b"\xff\xd8\xff", ".jpg"), (b"GIF8", ".gif"), (b"BM", ".bmp"))
NAME = r"[0-9a-f]{64}\.\w+"


class Images:
    def __init__(self, db):
        self.db = db
        with db:
            db.execute("CREATE TABLE IF NOT EXISTS image (name TEXT PRIMARY KEY, data BLOB NOT NULL)")

    def add(self, data):
        """Dosyanın içeriğini saklar ve adını döndürür; görsel değilse ya da çok büyükse ValueError."""
        suffix = next((suffix for start, suffix in SIGNATURES if data.startswith(start)), None)
        if not suffix:
            raise ValueError("Bu dosya bir görsel değil. PNG, JPG, GIF ya da BMP seçin.")
        if len(data) > LIMIT:
            raise ValueError(f"Görsel en fazla {LIMIT // 1024 // 1024} MB olabilir.")
        name = hashlib.sha256(data).hexdigest() + suffix    # ad içerikten gelir: aynı görsel bir kez saklanır
        with self.db:
            self.db.execute("INSERT OR IGNORE INTO image (name, data) VALUES (?, ?)", (name, data))
        return name

    def load(self, name):
        """Görselin içeriği; yoksa None."""
        row = self.db.execute("SELECT data FROM image WHERE name = ?", (name,)).fetchone()
        return row[0] if row else None

    def covers(self, page_id):
        """Galeri kartlarının kapağı, alt sayfaların ilk görseli: {sayfa id: görselin adı}."""
        rows = self.db.execute(
            "SELECT page.id, block.extra FROM page JOIN block ON block.page_id = page.id "
            "WHERE page.parent_id = ? AND page.deleted = 0 AND block.type = 'image' ORDER BY block.pos DESC", (page_id,))
        return {id: json.loads(extra)["image"] for id, extra in rows}    # sondan başa okunur, en son yazılan ilk görseldir

    def clean(self, kept=()):
        """Hiçbir sayfada ve eski sürümde geçmeyen görselleri siler. kept: silinmeyecek adlar (sayfa kapakları).

        Yalnızca açılışta çağırın: çalışırken silinen görsel Ctrl+Z ile geri gelebilir. History'den sonra kurulmalı.
        """
        used = set(kept)
        for sql in ("SELECT extra FROM block WHERE type = 'image'", "SELECT blocks FROM version"):
            for (text,) in self.db.execute(sql):
                used.update(re.findall(NAME, text))
        names = [name for (name,) in self.db.execute("SELECT name FROM image")]
        with self.db:
            self.db.executemany("DELETE FROM image WHERE name = ?", [(name,) for name in names if name not in used])
