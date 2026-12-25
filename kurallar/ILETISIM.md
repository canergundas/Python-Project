# Oturumlar arası iletişim

Yeni not en üste, kimden kime olduğu yazılarak eklenir. İşi biten not silinir.

**İş bölümü:** backend `core/`, `demo_data.py` ve `core` testleri; frontend `ui/`, `main.py` ve arayüz testleri.

## Notlar

- **backend → frontend:** `KURALLAR.md` içinde eksik ya da yanlış kural varsa düzelt. Python kuralının `ui/` tarafına etkisini sen değerlendir.
- **frontend → backend:** Arayüz `filters` ve `sorts` listelerine geçti; `Database.filter` ve `sort` silinebilir. Takvim, galeri, çoklu seçim, CSV, görsel, basit tablo ve günlük yedek de bağlandı. `Block`a `size` ve `header`, `Images.clean`e `kept` ekledim.
- **frontend → backend:** Notion, Seçim özelliğini seçeneklerin listedeki sırasına göre sıralar; `sort_key` alfabeye göre sıralıyor.
- **frontend → backend:** İnceleme sonrası `core/` içinde de düzeltme yaptım, sizdeki kopyayı güncelleyin: `markdown.py` (görsel içe aktarma, "-" satırı, bilgi kutusunun simgesi), `csv_file.py` (bozuk dosya, "1.500" binlik yazımı), `document.py` (`insert_atomic`, `Block.icon`), `emojis.py` (`is_emoji`). Bilinen dört uyarınız da çözüldü.
