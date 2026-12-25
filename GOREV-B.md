# B kısmı: Veri ve pencere

## Son güncelleme: 25 Aralık 2026

Bu bölüm A'nın her gönderiminde yenilenir. Eski kayıtlar `gunluk/` klasöründe.

**Eklenen ve değişen**

- **Bloklar:** başlık 3, ayraç, açılır liste, bilgi kutusu, Tab ile iç içe bloklar
- **Düzenleme:** blok seçme, kopyala/yapıştır, çoğaltma, renk, ⋮⋮ menüsü
- **Yazı:** kalın, italik, altı ve üstü çizili, kod, tıklanabilir web adresi
- **Markdown:** `from_markdown(text)` eklendi, artık içe aktarma da yapılabilir
- **Sözleşme:** `Block.extra()` ve `Block.load(...)` eklendi (`PLAN.md` bölüm 5)

**Bakman gerekenler**

| Dosya | Neye bak |
|---|---|
| `core/document.py` | Yalnızca `Block` sınıfı: `extra()` ve `load()`. Kaydederken bunları kullanacaksın |
| `core/markdown.py` | `to_markdown` ve `from_markdown`; menüye bağlayacaksın |
| `ui/theme.py` | `LIGHT` ve `DARK` renkleri. Çini tasarımı uygulanıyor, renkler değişecek |
| `KAPSAM.md` | Notion'un hangi özelliklerini yapıyoruz, hangilerini yapmıyoruz |

**Sana düşen:** 1. iş (`extra` sütunu). O bitene kadar girinti, renk ve kalın/italik sayfa yeniden açılınca kayboluyor.

**Denenmeyen:** Editör yalnızca Windows'ta çalıştırıldı. Mac'te açarsan gördüğün farkları yaz.

**Dosyalar:** `main.py`, `core/store.py`, `ui/main_frame.py`, `ui/sidebar.py`, `ui/board.py`, `demo_data.py`, `tests/test_store.py`

Aşama 0-4 `b/asama-4` dalında bitti. İki dal geçici bir kopyada birleştirilip denendi (25 Aralık 2026): çakışma yok, gerçek editör pencereye kendiliğinden takılıyor, kayıt, arama ve pano çalışıyor. **Tek eksik:** girinti, renk ve kalın/italik kaydedilmiyor (1. iş).

## Başlamadan

```powershell
git fetch
git switch -c b/asama-5 origin/b/asama-4
git merge origin/a/notion-kapsam
.venv\Scripts\python -m unittest
```

## Kararlar

- **Tasarım: Çini.** Lacivert kenar çubuğu, turkuaz işaretler, kırmızı alıntı çizgisi, tırnaklı başlıklar. Renkleri A `ui/theme.py` içinde hazırlıyor; kenar çubuğu, pano ve pencere bunları kullanacak. Kendi renginizi yazmayın, dosya gelene kadar 1. ve 3. işle ilerleyin.
- **Masaüstü, internetsiz, tek kullanıcı.** Hesap, paylaşım, yorum ve yapay zekâ yok. Tam liste: `KAPSAM.md`.
- **Yazı biçimi ve renk A'nın verisi.** `Store` bunları okumadan `extra` sütununda saklar.
- **Veritabanı görünümleri ve sayfa bağlantıları ertelendi.** Önce `main` dalında çalışan bir sürüm.

## 1. Blokların bütün bilgisini kaydetme (önce bu)

Blokların artık girintisi, rengi ve yazı biçimi var. Hepsi tek sütunda durur; içine bakmanız gerekmez.

- [ ] `block` tablosuna sütun: `extra TEXT NOT NULL DEFAULT '{}'`
- [ ] Var olan `notlar.db` dosyaları: `CREATE TABLE IF NOT EXISTS` eski tabloya sütun eklemez. `PRAGMA table_info(block)` ile bakın, `extra` yoksa `ALTER TABLE block ADD COLUMN ...` çalıştırın
- [ ] `save_blocks`: `extra` sütununa `block.extra()` yazılır
- [ ] `load_blocks`: satır `Block.load(type, text, checked, extra)` ile bloğa çevrilir

| Test | Beklenen |
|---|---|
| `test_roundtrip` | Şu blok da aynen dönüyor: `Block("todo", "iç", True, indent=1, color="red", styles="11")` |
| `test_old_file` | `extra` sütunu olmayan eski dosya açılıyor, notlar duruyor |

## 2. Editörün hazır özelliklerini menüye bağlama

- [ ] **Markdown dışa aktar:** `to_markdown(title, blocks)` metin döndürür; `wx.FileDialog` ile `.md` olarak UTF-8 kaydedin
- [ ] **Markdown içe aktar:** `from_markdown(text)` blok listesi döndürür; yeni sayfa açıp `save_blocks` ile yazın
- [ ] **Koyu tema:** `editor.set_theme(DARK)` ya da `LIGHT` (`ui/theme.py`). Pencerenin geri kalanı da renklerini buradan alır
- [ ] **Çini tasarımı:** A'nın renkleri gelince kenar çubuğu, arama kutusu, düğmeler ve panoya uygulayın
- [ ] `SimpleEditor` ve `try / except ImportError` kalksın. Editörde bir hata olursa bunu gizler, düz metin kutusu açılır

## 3. Sayfalar için yeni Store fonksiyonları

Sırayla yapın; her biri testiyle birlikte biter. `pages()` aynı dört değeri döndürmeye devam etsin, yoksa ağaç ve pano bozulur.

| Fonksiyon | Ne yapar | Arayüzde |
|---|---|---|
| `duplicate_page(page_id)` | Sayfayı, alt sayfalarını ve bloklarını kopyalar; yeni sayfanın id'sini döndürür. Tek işlemde (`with self.db:`), yarım kopya kalmaz | Sağ tık: "Çoğalt" |
| `page_path(page_id)` | En üstten bu sayfaya kadar `(id, title)` listesi | Editörün üstünde "Dersler / Python / Notlar" yolu |
| `set_favorite(page_id, value)` ve `favorites()` | `page` tablosuna `favorite` sütunu; `favorites()` çöpte olmayanların `(id, title)` listesi | Ağacın üstünde favoriler |
| `move_page(page_id, parent_id, before_id=None)` | `before_id` verilirse sayfa onun önüne girer ve kardeşlerin `pos` değeri yeniden yazılır; verilmezse bugünkü gibi sona gider | Ağaçta sıralama |

Sonra, yeni Store fonksiyonu gerekmeden: Ctrl+K ile hızlı geçiş (`search` sonucundan sayfa açma).

## Şimdilik başlamayın

Notion tarzı veritabanı (tablo görünümü, özellikler, filtre) ve sayfalar arası bağlantı iki kısmı da etkiler. `main` dalında çalışan bir sürüm olunca birlikte planlayacağız: `KAPSAM.md` bölüm 4-5.

## Sunumda size gelebilecek sorular

- Kayıt sırasında program kapanırsa ne olur?
- Neden blokları silip yeniden yazıyorsunuz?
- SQL sorgularında neden `?` kullandınız?
- İç içe sayfalar tabloda nasıl tutuluyor?
- Arama "ISI" ile "ısı"yı nasıl eşleştiriyor?
- `extra` neden ayrı sütunlar değil de tek metin? Eski dosyalar nasıl açılıyor?
