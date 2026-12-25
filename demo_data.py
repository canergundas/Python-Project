"""Sunum için örnek içerik (veya performans testi için N sayfa) üretir.

Kullanım:
    python demo_data.py demo.db
    python demo_data.py --count 100 yuz_sayfa.db
"""

import argparse
from pathlib import Path

from core.database import Database, DatabaseStore, Property
from core.document import Block
from core.store import Store


def create_demo(path):
    store = Store(str(path))
    try:
        dersler = store.add_page(None, "Ders Notları")
        store.save_blocks(
            dersler,
            [
                Block("h1", "Güz Dönemi Dersleri"),
                Block("text", "Tüm ders notları ve proje planları burada toplanır."),
                Block("bullet", "Python Programlama"),
                Block("bullet", "Veritabanı Sistemleri"),
                Block("quote", "Az, sade ve anlatılabilir kod en iyi koddur."),
            ],
        )

        python_sayfa = store.add_page(dersler, "Python Projesi")
        store.save_blocks(
            python_sayfa,
            [
                Block("h1", "Notion Klonu"),
                Block("h2", "Mimari"),
                Block("number", "core/: iş mantığı ve SQLite veritabanı"),
                Block("number", "ui/: wxPython pencere, ağaç ve blok editörü"),
                Block("code", "with self.db:\n    self.db.execute('DELETE FROM block WHERE page_id = ?', (page_id,))"),
            ],
        )

        yapilacaklar = store.add_page(python_sayfa, "Teslim Listesi")
        store.save_blocks(
            yapilacaklar,
            [
                Block("h2", "Sunum Öncesi"),
                Block("todo", "Otomatik testleri çalıştır", checked=True),
                Block("todo", "Türkçe arama testini göster (İstanbul / ISI)", checked=True),
                Block("todo", "Satır satır kod provası yap", checked=False),
            ],
        )

        kisisel = store.add_page(None, "İstanbul Gezi Planı")
        store.save_blocks(
            kisisel,
            [
                Block("h1", "Hafta Sonu Rotası"),
                Block("text", "Müze kartı ile %50 indirimli giriş yapılabilir."),
                Block("todo", "Boğaz vapur saatlerine bak", checked=False),
                Block("table", "Durak\tSaat\nEminönü\t10.00\nÜsküdar\t13.00", header=True),
                Block("page", "Ders Notları", page=dersler),
            ],
        )

        odevler = store.add_page(None, "Ödevler")
        data = DatabaseStore(store.db)
        database = Database(
            [
                Property(1, "Durum", "select", ["Yapılacak", "Sürüyor", "Bitti"]),
                Property(2, "Teslim", "date"),
                Property(4, "Etiket", "multi_select", ["Python", "Sunum", "Rapor"]),
                Property(3, "Puan", "number"),
            ],
            group=1,
        )
        data.save(odevler, database)
        data.add_rows(
            odevler,
            [
                ("Proje raporu", {1: "Sürüyor", 2: "2027-01-08", 3: "30", 4: "Python\nRapor"}),
                ("Kod provası", {1: "Yapılacak", 2: "2027-01-11", 4: "Python\nSunum"}),
                ("Konu seçimi", {1: "Bitti", 2: "2026-12-24", 3: "10"}),
            ],
        )

        for page_id, icon in ((dersler, "📚"), (python_sayfa, "🐍"), (kisisel, "🌉"), (odevler, "✅")):
            store.set_icon(page_id, icon)
        store.set_favorite(python_sayfa, True)
    finally:
        store.close()


def create_many(path, count):
    store = Store(str(path))
    try:
        parents = []
        for i in range(1, count + 1):
            parent_id = parents[(i - 1) % len(parents)] if parents and i % 3 != 1 else None
            pid = store.add_page(parent_id, f"Sayfa {i:03d}")
            store.save_blocks(
                pid,
                [
                    Block("h1", f"Başlık {i}"),
                    Block("text", f"Örnek içerik satırı — İstanbul, ISI ve %50 testi (#{i})."),
                ],
            )
            if len(parents) < 10:
                parents.append(pid)
    finally:
        store.close()


def main():
    parser = argparse.ArgumentParser(description="Notion Klon demo verisi üretici")
    parser.add_argument("output", nargs="?", default="demo.db", help="Hedef .db dosyası")
    parser.add_argument("--count", type=int, default=0, help="Belirtilirse N adet test sayfası üretir")
    args = parser.parse_args()

    out = Path(args.output)
    if out.exists():    # yanlışlıkla gerçek not dosyası verilirse silinmesin
        parser.error(f"{out} zaten var. Önce silin ya da başka bir ad verin.")

    if args.count > 0:
        create_many(out, args.count)
        print(f"{args.count} sayfalık dosya oluşturuldu: {out}")
    else:
        create_demo(out)
        print(f"Demo dosyası oluşturuldu: {out}")


if __name__ == "__main__":
    main()
