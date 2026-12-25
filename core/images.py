"""Notlara eklenen görseller. Dosyanın kendisi veritabanında durur; aslı silinse ya da taşınsa da not bozulmaz."""


class ImageStore:
    def __init__(self, db):
        self.db = db
        with db:
            db.execute("CREATE TABLE IF NOT EXISTS image (id INTEGER PRIMARY KEY, data BLOB NOT NULL)")

    def add(self, data):
        with self.db:
            return self.db.execute("INSERT INTO image (data) VALUES (?)", (data,)).lastrowid

    def load(self, image_id):
        """Dosyanın içeriği; görsel yoksa None."""
        row = self.db.execute("SELECT data FROM image WHERE id = ?", (image_id,)).fetchone()
        return row[0] if row else None
