# B kısmı: Veri ve pencere

## Son güncelleme: 26 Aralık 2026

Bu bölüm A'nın her gönderiminde yenilenir. Eski kayıtlar `gunluk/` klasöründe.

**Eklenen ve değişen**

- **Pencere (yeni):** kenar çubuğu, üst çubuk, Ctrl+K, çöp kutusu ve favoriler Notion görünüşünde; veritabanı, sürüm geçmişi ve sayfa bağlantıları pencereye bağlandı. Senin `b/asama-4` kodun da artık bu dalda
- **Görünüş (yeni):** Çini kalktı, editör Notion'un koyu temasıyla açılıyor. Çizilmiş onay kutuları, sayfa adı, `+` düğmesi, boş satır ipuçları, bölümlü `/` menüsü
- **Bloklar:** başlık 3, ayraç, açılır liste, bilgi kutusu, Tab ile iç içe bloklar
- **Düzenleme:** blok seçme, kopyala/yapıştır, çoğaltma, renk, ⋮⋮ menüsü
- **Yazı:** kalın, italik, altı ve üstü çizili, kod, tıklanabilir web adresi
- **Markdown:** `from_markdown(text)` eklendi, artık içe aktarma da yapılabilir
- **Sayfa bağlantıları (yeni):** `[[` ile bağlantı, `/` menüsünden alt sayfa ve içindekiler.
- **Veritabanı (yeni):** bir sayfa tablo, liste ya da pano olabiliyor; alt sayfaları satır oluyor.
- **Sürüm geçmişi (yeni):** sayfanın eski hâllerini saklar, eskisine döner.
- **Sözleşme:** `Block.extra()` ve `Block.load(...)` eklendi (`PLAN.md` bölüm 5)

**Bakman gerekenler**

| Dosya | Neye bak |
|---|---|
| `core/document.py` | Yalnızca `Block` sınıfı: `extra()` ve `load()`. `Store` kaydederken bunları kullanıyor |
| `core/markdown.py` | `to_markdown` ve `from_markdown`; "⋯" menüsünden çağrılıyor |
| `core/history.py`, `ui/history_dialog.py` | Kaç dakikada bir sürüm açıldığı ve `HistoryDialog`; "⋯" menüsünden açılıyor |
| `ui/database_view.py` | `DatabaseView(parent, store, on_open, on_change)`, `show(page_id)` ve `commit()`. `Store`'dan yalnızca `add_page`, `rename_page`, `trash_page` ve `db` kullanır |
| `ui/theme.py` | `LIGHT` ve `DARK` renkleri. Notion'un koyu teması. `icon()` ince çizgili simgeleri verir |
| `ui/main_frame.py`, `ui/sidebar.py` | Senin dosyaların, büyük ölçüde değişti. Hocaya anlatacağın için baştan oku |
| `ui/page_list.py`, `ui/top_bar.py`, `ui/page_menu.py`, `ui/quick_find.py`, `ui/trash_dialog.py` | Pencerenin yeni parçaları |
| `KAPSAM.md` | Notion'un hangi özelliklerini yapıyoruz, hangilerini yapmıyoruz |

**Sana düşen:** `core/store.py` içinde üçü, testleriyle: `duplicate_page`, `move_page(..., before_id=None)` ve üst sayfayı geri yükleme hatası. `before_id` bitince `ui/page_list.py` içindeki `CAN_ORDER` değerini `True` yapın; sürükleyerek sıralama arayüzde hazır.

**Bilmen gereken:** `ui/board.py` duruyor ama bağlı değil, çünkü pano artık veritabanı görünümü. `SimpleEditor` kalktı.

**Denenmeyen:** Gerçek fare ve klavyeyle uzun kullanım. Program yalnızca Windows'ta çalıştırıldı. Mac'te açarsan gördüğün farkları yaz.

**Dosyalar:** `main.py`, `core/store.py`, `ui/main_frame.py`, `ui/sidebar.py`, `ui/board.py`, `demo_data.py`, `tests/test_store.py`

Aşama 0-4 `b/asama-4` dalında bitti ve `a/notion-kapsam` dalına alındı. Yeni işe oradan başlayın.

## Başlamadan

```powershell
git fetch
git switch -c b/asama-5 --no-track origin/a/notion-kapsam
.venv\Scripts\python -m unittest
```

## Kararlar

- **Tasarım: Notion'un koyu teması.** Çini'den vazgeçildi. Renkleri ve ölçüleri A `ui/theme.py` içinde hazırlıyor; pencerenin görünüşünü de A sürdürüyor. **`main_frame.py` ve `sidebar.py` içinde büyük değişikliğe başlamayın**, yoksa aynı yeri ikimiz birden yazarız. İşiniz "Son güncelleme" bölümünde.
- **Masaüstü, internetsiz, tek kullanıcı.** Hesap, paylaşım, yorum ve yapay zekâ yok. Tam liste: `KAPSAM.md`.
- **Yazı biçimi ve renk A'nın verisi.** `Store` bunları okumadan `extra` sütununda saklar.
- **Veritabanı, sürüm geçmişi ve sayfa bağlantıları A'da.** Kendi tablolarını kendileri kurar, `Store` değişmez.

## 1. Blokların bütün bilgisini kaydetme (önce bu)

Blokların artık girintisi, rengi ve yazı biçimi var. Hepsi tek sütunda durur; içine bakmanız gerekmez.

- [x] `block` tablosuna sütun: `extra TEXT NOT NULL DEFAULT '{}'`
- [x] Var olan `notlar.db` dosyaları: `CREATE TABLE IF NOT EXISTS` eski tabloya sütun eklemez. `PRAGMA table_info(block)` ile bakın, `extra` yoksa `ALTER TABLE block ADD COLUMN ...` çalıştırın
- [x] `save_blocks`: `extra` sütununa `block.extra()` yazılır
- [x] `load_blocks`: satır `Block.load(type, text, checked, extra)` ile bloğa çevrilir

| Test | Beklenen |
|---|---|
| `test_roundtrip` | Şu blok da aynen dönüyor: `Block("todo", "iç", True, indent=1, color="red", styles="11")` |
| `test_old_file` | `extra` sütunu olmayan eski dosya açılıyor, notlar duruyor |

## Düzeltilecek hatalar

İki kısım birleştirilip bağımsız olarak incelendi. "Denendi" yazanlar çalıştırılarak görüldü.

- [x] **Sayfa okunamazsa başka sayfanın üstüne yazılabilir** (`main_frame.py`, `open_page`). `current_page_id`, `load_blocks` başarılı olmadan değişiyor; okuma hata verirse editörde eski sayfa kalıyor ve ilk tuşta yeni sayfanın üstüne kaydediliyor. Önce okuyun, sonra `current_page_id` değiştirin.
- [x] **Aramadan sonra yanlış sayfa siliniyor** (`sidebar.py`, `_on_result_select`). Alfa açıkken Beta'yı arayıp açın, aramayı kapatın: editörde Beta, ağaçta Alfa seçili, "Sil" Alfa'yı siliyor. Sonuç açılırken `select_page(id)` çağırın. Denendi.
- [x] **Pano açıkken Ctrl+Z görünmeyen sayfayı değiştiriyor** (`main_frame.py`). Pano açıkken geri al çalışmasın; arama kutusundayken Ctrl+Z arama yazısını geri alsın. Denendi.
- [x] **Ad değiştirince ya da sayfa taşıyınca geri alma geçmişi siliniyor**, taşınan sayfa kendiliğinden açılıyor (`sidebar.py`, `refresh`). Açık sayfa değişmediyse yeniden yüklemeyin. Denendi.
- [ ] **Üst sayfa geri yüklenince daha önce ayrıca silinen alt sayfa da dönüyor** (`store.py`, `restore_page`). Denendi.
- [x] `SimpleEditor` ve `try / except ImportError` kalksın: editörde bir hata olursa düz kutu açılır ve bütün biçimler silinerek kaydedilir.
- [x] Sayfayı kendi üstüne bırakınca hata penceresi açılıyor; sessizce geçilsin.

Her düzeltmenin `core/` tarafında testi olsun.

## 2. Editörün hazır özelliklerini menüye bağlama

- [x] **Markdown dışa aktar:** `to_markdown(title, blocks)` metin döndürür; `wx.FileDialog` ile `.md` olarak UTF-8 kaydedin
- [x] **Markdown içe aktar:** `from_markdown(text)` blok listesi döndürür; yeni sayfa açıp `save_blocks` ile yazın
- [ ] **Koyu tema:** `editor.set_theme(DARK)` ya da `LIGHT` (`ui/theme.py`). Pencerenin geri kalanı da renklerini buradan alır
- [x] **Notion görünüşü:** A'nın renkleri gelince kenar çubuğu, arama kutusu, düğmeler ve panoya uygulayın

## 3. Sayfalar için yeni Store fonksiyonları

Sırayla yapın; her biri testiyle birlikte biter. `pages()` aynı dört değeri döndürmeye devam etsin, yoksa ağaç ve pano bozulur.

| Fonksiyon | Ne yapar | Arayüzde |
|---|---|---|
| `duplicate_page(page_id)` | Sayfayı, alt sayfalarını ve bloklarını kopyalar; yeni sayfanın id'sini döndürür. Tek işlemde (`with self.db:`), yarım kopya kalmaz | Sağ tık: "Çoğalt" |
| `page_path(page_id)` | En üstten bu sayfaya kadar `(id, title)` listesi | Editörün üstünde "Dersler / Python / Notlar" yolu |
| `set_favorite(page_id, value)` ve `favorites()` | `page` tablosuna `favorite` sütunu; `favorites()` çöpte olmayanların `(id, title)` listesi | Ağacın üstünde favoriler |
| `move_page(page_id, parent_id, before_id=None)` | `before_id` verilirse sayfa onun önüne girer ve kardeşlerin `pos` değeri yeniden yazılır; verilmezse bugünkü gibi sona gider | Ağaçta sıralama |

Sonra, yeni Store fonksiyonu gerekmeden:

- [x] Ctrl+K ile hızlı geçiş (`search` sonucundan sayfa açma)
- [x] Sayfa adını editörün üstünde tıklayıp değiştirme; yeni sayfa pencere sormadan "Adsız" açılsın
- [x] Geri / ileri (Alt+Sol, Alt+Sağ)
- [ ] Son açılan sayfa ve kapalı dallar hatırlansın; şu an her işlemde bütün ağaç açılıyor

## 4. Sürüm geçmişini bağlama

1. iş bittikten sonra. Tabloyu `History` kendisi kurar, `Store` değişmez.

- [x] Açılışta: `self.history = History(self.store.db)`
- [x] Sayfa açılınca ve her başarılı kayıttan sonra: `self.history.add(page_id, blocks)`. Son sürüm 10 dakikadan yeniyse kendisi bir şey yapmaz
- [x] Sayfa menüsüne "Sürüm geçmişi…":

```python
with HistoryDialog(self, self.history, self.current_page_id) as dialog:
    if dialog.ShowModal() == wx.ID_OK:
        self.editor.restore(dialog.chosen_blocks())    # Ctrl+Z ile vazgeçilebilir
```

Deneme: bir sayfaya yazın, hepsini silin, eski sürüme dönün, programı kapatıp açın; yazı durmalı.

## 5. Veritabanını bağlama

1. iş ve "Düzeltilecek hatalar" bittikten sonra. Tabloları `DatabaseView` kendisi kurar, `Store` değişmez.

- [x] Editörün yanına, gizli: `self.database_view = DatabaseView(parent, self.store, self.open_page, on_change)`. `on_change` sayfa ağacını yeniler ama açık sayfayı yeniden yüklemez
- [x] Sayfa açılınca: `self.database_view.data.load(page_id)` `None` değilse editör yerine `DatabaseView` görünür ve `show(page_id)` çağrılır
- [x] Sayfa menüsüne "Veritabanına çevir": `self.database_view.data.save(page_id, Database.new())`, sonra sayfa yeniden açılır
- [x] Sayfa menüsüne "Normal sayfaya çevir": **önce onay sorun**, sonra `data.remove(page_id)`. Satırlar sayfa olarak kalır ama Durum, Tarih gibi bütün değerleri silinir
- [x] Pencere kapanmadan ve başka sayfaya geçmeden önce `self.database_view.commit()`; yoksa yarım yazılmış hücre kaybolur
- [x] Sizin `ui/board.py` panonuz şimdilik kalsın. Bu bağlanınca ikisini karşılaştırıp birini seçeceğiz

Deneme: sayfayı veritabanına çevirin, iki satır ekleyin, tarih yazın, panoda kart taşıyın, kapatıp açın; hepsi durmalı.

## 6. Sayfa bağlantılarını bağlama

1. iş bittikten sonra; bağlantının hedefi `extra` sütununda durur.

- [x] Editörü `Editor(parent, on_change, pages)` ile kurun. `pages` üç fonksiyonu olan bir nesnedir, pencerenin kendisi olabilir:
  - `page_titles()` silinmemiş sayfaları `{id: ad}` olarak verir
  - `open_page(id)` sayfayı açar ve ağaçta seçer
  - `set_title(title)` açık sayfanın adını kaydeder ve ağaçta yeniler. Sayfayı `editor.show(document, title)` ile açın, büyük ad sayfanın içinde görünür
  - `create_page(title)` açık sayfanın altına sayfa ekler, ağacı yeniler, id döndürür. Açık sayfayı yeniden yüklemez
- [x] Sayfanın altında "Bu sayfaya bağlantı verenler": `core.links.backlinks(self.store.db, page_id)` → `(id, ad)` listesi

## Sunumda size gelebilecek sorular

- Kayıt sırasında program kapanırsa ne olur?
- Neden blokları silip yeniden yazıyorsunuz?
- SQL sorgularında neden `?` kullandınız?
- İç içe sayfalar tabloda nasıl tutuluyor?
- Arama "ISI" ile "ısı"yı nasıl eşleştiriyor?
- `extra` neden ayrı sütunlar değil de tek metin? Eski dosyalar nasıl açılıyor?
