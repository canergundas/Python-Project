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
- [ ] Bütün A dosyalarını satır satır anlatabilme

## Önerilen ek özellikler (B → A, inceleme ve ortak karar için)

- [ ] **Tüm çalışma alanını Markdown klasörüne dışa aktar** (`core/export.py` ve `tests/test_export.py` B tarafından hazırlandı; `ui/page_menu.py` menüsüne `wx.DirDialog` + `export_all(self.store, folder)` ile bağlanabilir)
- [ ] **Kod bloğunda sözdizimi renklendirme** (dış kütüphanesiz, Python `tokenize` modülüyle)
- [ ] **Tablo altı otomatik hesaplama** (`Toplam`, `Ortalama`, `Sayı`, `Boş`)
- [ ] **Sayfa içi bulma** (`Ctrl+F` ile açık sayfada eşleşme vurgulama ve `Sonraki / Önceki`)
- [ ] **Sayfa şablonları** (`duplicate_page` hazır; "Şablon" işaretli sayfadan tek tıkla kopya)
- [ ] **Sayfayı kilitleme** (salt okunur mod; `page_look` + `⋯` menüsü)
- [ ] *(Bonus)* **Veritabanında Formül sütunu** (`eval` olmadan güvenli Python `ast` hesaplayıcı)

## Windows'ta bakılacak

Windows 10'da (%125) denendi: başlık çubuğu, web adresi rengi, simgeler, menüde seçim, görsel boyutlandırma, takvimde sürükleme, tarih seçici, tabloda Ctrl+Z tamam. Kalanlar:

- [x] Renkli emoji (açık ve koyu tema) ve temiz kapanış
- [x] Yüzde 125 ekran ölçeği
- [x] Kısa sayfada kaydırma oku yok, uzun sayfada koyu çubuk var
- [ ] Yüzde 125'te emojinin yeni boyu: Wine'da denendi, Windows'ta denenmedi
- [ ] Yüzde 150 ekran ölçeği: yalnızca Wine'da denendi
- [ ] Tek satırlık kod bloğunun altında fazladan boşluk görüldü; nedeni aranıyor
- [ ] Açık temada veritabanı görünümleri, satır sayfası ve Ctrl+K
- [ ] Tabloya gerçek klavyede AltGr ile `@ # { €` yazma
- [ ] Gerçek ekran görüntüsünü Ctrl+V ile yapıştırma
- [ ] Windows 11'de menülerin yuvarlak köşesi ve gölgesi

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
