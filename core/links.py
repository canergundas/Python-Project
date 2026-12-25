"""Sayfalar arası bağlantılar. Bağlantı, "page" türünde bir bloktur; hedefi blokun extra sütunundadır."""


def fold(text):
    """Arama için: büyük/küçük harf ve Türkçe i harfleri fark etmez."""
    return text.replace("İ", "i").replace("I", "i").replace("ı", "i").lower()


def backlinks(db, page_id):
    """Bu sayfaya bağlantı veren sayfalar: (id, title) listesi."""
    return db.execute(
        "SELECT DISTINCT page.id, page.title FROM block JOIN page ON page.id = block.page_id "
        "WHERE block.type = 'page' AND json_extract(block.extra, '$.page') = ? "
        "AND page.deleted = 0 AND page.id != ? ORDER BY page.title", (page_id, page_id)).fetchall()
