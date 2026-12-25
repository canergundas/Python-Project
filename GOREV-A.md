# A kısmı: Editör

Önce `PLAN.md` dosyasını okuyun; sözleşme ve ortak testler orada.

**Durum:** Kod bitti, otomatik testler geçiyor (`gunluk/2026-12-25.md`). Aşağıdakiler kaldı.

**Dosyalar:** `core/document.py`, `core/markdown.py`, `ui/editor.py`, `ui/block_row.py`, `ui/slash_menu.py`, `ui/theme.py`, `tests/test_document.py`, `tests/test_markdown.py`, `tests/test_editor.py`

```powershell
.venv\Scripts\python -m ui.editor
.venv\Scripts\python -m unittest
```

## Kalan işler

- [ ] Editörü klavye ve fareyle elle deneme (aşağıdaki liste)
- [ ] B ile birleştirme testleri: `PLAN.md` bölüm 7
- [ ] B'nin menüsüne bağlanacaklar: geri al / yinele, Markdown dışa aktarma, koyu tema
- [ ] Bütün A dosyalarını satır satır anlatabilme

## Arka uçtan gelenler

Verisi ve testleri hazır, arayüze bağlanacak olanlar. Bağlananı işaretleyin.

- [ ] **Sayfa simgesi:** `store.icons()` → `{id: emoji}`, `store.set_icon(id, emoji)`; boş yazı simgeyi kaldırır
- [ ] **Son açılanlar:** sayfa açılınca `store.mark_opened(id)`; Ctrl+K boşken `store.recent()` → `(id, ad)` listesi. Program kapanınca da hatırlanır, `visited` ise unutulur
- [ ] **Ayrıntılı arama:** `store.find(yazı)` → `(id, ad, bulunan satır, düzenlenme zamanı)`. Adında geçenler önce gelir. Zaman ISO yazısıdır, eski sayfalarda boştur
- [ ] **Mac:** `ui/history_dialog.py` içindeki `ctypes.windll` yalnızca Windows'ta var; Linux'ta sürüm geçmişi açılırken hata veriyor, Caner'in Mac'inde de verir

- [ ] **Çoklu seçim:** `"multi_select"` türü. Değer, seçeneklerin alt alta yazılmış hâlidir: `"\n".join(seçilenler)`; `show_value` virgülle gösterir. Önce `ui/widgets.py` içindeki simge listesine eklenmeli, yoksa tablo başlığı `KeyError` veriyor
- [ ] **Birden çok filtre ve sıralama:** `database.filters` ve `database.sorts` listeleri. Eski `filter` ve `sort` hâlâ çalışıyor ama listeyi tek öğeye indirir; arayüz listelere geçince `core/database.py` içinden silinecek. Yeni işlemler: `"is not"`, `"does not contain"`
- [ ] **Takvim:** `database.month(satırlar, yıl, ay)` → haftalar, her gün `(tarih, satırlar)`. Tarih özelliği `database.date` ile seçilir. Görünüm adı `"calendar"`
- [ ] **Galeri:** `data.previews(sayfa)` → `{satır id: yazının başı}`. Görünüm adı `"gallery"`
- [ ] **CSV:** `to_csv(database, satırlar)` metin verir, `utf-8-sig` ile kaydedin. Alırken: `database, satırlar = from_csv(metin)`, `data.save(sayfa, database)`, `data.add_rows(sayfa, satırlar)`; boş dosyada `ValueError`
- [ ] **Tablo bloğu:** `Block("table", core.table.NEW)`. Çizerken `cells(block.text)`; değişince `document.set_text(i, set_cell(...))`. Satır ve sütun işlemleri de `core/table.py` içinde; bunlardan önce `end_typing()` çağrılırsa ayrı geri alınır. Markdown tablosu yapıştırınca bu blok zaten geliyor, şimdilik düz yazı gibi görünür
- [ ] **Görsel bloğu:** `Images(store.db)`; `add(baytlar)` adı verir → `Block("image", açıklama, image=ad)`; `load(ad)` baytları verir. Galeri kapağı: `covers(sayfa)`. Açılışta `History` kurulduktan sonra bir kez `clean()`. Markdown'a aktarırken görselleri `.md` dosyasının yanına `images/` klasörüne yazın
- [ ] **Yedek:** açılışta `daily_backup(store.db, klasör)`; son 7 günü tutar

`table` ve `image`, `divider` gibi `ATOMIC` türlerdir: bütün olarak seçilir ve silinirler.

## Elle deneme

| Yapılacak | Beklenen |
|---|---|
| Fareye dokunmadan 10 satırlık not yaz | İmleç hiç kaybolmuyor |
| Boş satırda "/baş" yaz, Enter | Blok başlık olur |
| "/" menüsünde fareyle seç | Tür değişir, yazmaya devam edilebilir |
| Tutamaktan (⋮⋮) bloğu sürükle | Mavi çizgi yeri gösterir, blok oraya gider |
| Uzun sayfada bloğu alt kenara sürükle | Sayfa kayar |
| Başka programdan çok satırlı yazı yapıştır | Her satır ayrı blok olur |
| Esc, Shift+Aşağı, Ctrl+C, sonra Ctrl+V | Seçili bloklar aynen kopyalanır |
| Tutamağa (⋮⋮) tıkla | Tür, renk, çoğalt ve sil menüsü açılır |
| Açılır listeyi okundan kapat | Altındaki bloklar gizlenir |
| Yazı seçip Ctrl+B, sonra `**kalın**` yaz | İkisi de kalın olur, işaretler silinir |
| Yazıdaki web adresine tıkla | Tarayıcıda açılır |
| AltGr ile `@ # { €` yaz | Harfler çıkar, blok değişmez |

## Sunumda size gelebilecek sorular

- Enter'a basınca hangi fonksiyonlar sırayla çalışıyor? (`on_key` → `split` → `apply` → `sync` → `focus`)
- `sync` hangi satırların değiştiğini nasıl buluyor?
- Geri alma bellekte ne tutuyor, neden kopya alıyorsunuz?
- Blok mantığı neden arayüzden ayrı?
- Yukarı ok önceki bloğa ne zaman geçiyor, bunu nasıl anlıyorsunuz?
- İç içe bloklar neden ağaç değil de girintili düz liste? Bir bloğun alt blokları nasıl bulunuyor?
- Kalın ve italik bellekte nasıl tutuluyor? Blok ikiye bölününce ne oluyor?
- Rastgele testler neyi denetliyor, neden elle yazılan testler yetmiyor?
- Neden hazır büyüyen kutu yerine kendi `TextBox` sınıfınız var?
