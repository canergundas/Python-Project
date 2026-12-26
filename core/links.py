"""Sayfalar arası bağlantılar. Bağlantı, "page" türünde bir bloktur; hedefi blokun extra sütunundadır."""
import json


def fold(text):
    """Arama için: büyük/küçük harf ve Türkçe i harfleri fark etmez."""
    return text.replace("İ", "i").replace("I", "i").replace("ı", "i").lower()


def backlinks(db, page_id):
    """Bu sayfaya bağlantı veren sayfalar: (id, title) listesi."""
    links = db.execute(
        "SELECT page.id, page.title, block.extra FROM block JOIN page ON page.id = block.page_id "
        "WHERE block.type = 'page' AND page.deleted = 0 AND page.id != ? ORDER BY page.title", (page_id,))
    found = [(id, title) for id, title, extra in links if json.loads(extra).get("page") == page_id]
    return list(dict.fromkeys(found))    # aynı sayfadan iki bağlantı varsa bir kez
