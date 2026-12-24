# B kısmı: Veri ve pencere

Önce `PLAN.md` dosyasını okuyun; sözleşme ve ortak testler orada.

**Sorumluluk:** Notların saklanması ve editörün çevresindeki her şey. Veritabanı, ana pencere, sayfa ağacı, arama, pano.

**Dosyalar:** `main.py`, `core/store.py`, `ui/main_frame.py`, `ui/sidebar.py`, `ui/board.py`, `tests/test_store.py`

**A'yı beklemeden çalışma:** Gerçek editör gelene kadar sağ tarafa düz bir `wx.TextCtrl` koyun: her satır bir metin bloğu olsun. Sözleşme aynı kaldığı için sonra yalnızca bu parça değişir.

```powershell
.venv\Scripts\python main.py deneme.db
```

Kendi otomatik testleriniz:

```powershell
.venv\Scripts\python -m unittest tests.test_store
```

## Aşama 0: Store

- [ ] Tablolar (aşağıda) ve her bağlantıda `PRAGMA foreign_keys = ON`
- [ ] Sayfa işlemleri; `move_page` kendi altına taşımayı reddeder
- [ ] `save_blocks`: sayfanın bloklarını siler ve yeniden yazar, ikisi tek işlemde (`with self.db:`)
- [ ] Değerler her zaman `?` ile verilir, SQL metnine eklenmez

```sql
CREATE TABLE page (
  id        INTEGER PRIMARY KEY,
  parent_id INTEGER REFERENCES page(id) ON DELETE CASCADE,
  title     TEXT    NOT NULL DEFAULT '',
  pos       INTEGER NOT NULL DEFAULT 0,
  status    TEXT,                         -- pano sütunu; panoda değilse NULL
  deleted   INTEGER NOT NULL DEFAULT 0    -- çöp kutusu
);
CREATE TABLE block (
  id      INTEGER PRIMARY KEY,
  page_id INTEGER NOT NULL REFERENCES page(id) ON DELETE CASCADE,
  type    TEXT    NOT NULL,
  text    TEXT    NOT NULL DEFAULT '',
  checked INTEGER NOT NULL DEFAULT 0,
  extra   TEXT    NOT NULL DEFAULT '{}',  -- girinti, renk gibi alanlar; içine bakmanız gerekmez
  pos     INTEGER NOT NULL
);
```

`extra` sütununu A'nın kodu doldurur ve okur; blok özellikleri artsa da tablo değişmez:

- **Kaydederken:** `(block.type, block.text, block.checked, block.extra())`
- **Okurken:** `Block.load(type, text, checked, extra)`

**Otomatik test** (her test geçici bir klasörde yeni dosya açar)

| Test | Beklenen |
|---|---|
| `test_roundtrip` | Kaydet, kapat, aç: bloklar birebir aynı (`==`); "ığüşöçİ", girinti ve renk dahil |
| `test_failed_save` | Kaydın ortasında hata çıkarsa eski içerik duruyor |
| `test_tree` | Sayfa kendine veya alt sayfasına taşınamaz; silinince alt sayfalar ve bloklar da gider |

**Elle test:** `Store` ile bir dosya oluşturun, programı kapatıp aynı dosyayı yeniden açın. Sayfalar duruyor olmalı.

## Aşama 1: Pencere, sayfa ağacı, otomatik kayıt

- [ ] Ana pencere: solda `Sidebar`, sağda editör (`wx.SplitterWindow`)
- [ ] Sayfa ağacı (`wx.TreeCtrl`): ekleme, alt sayfa ekleme, adlandırma, onaylı silme
- [ ] Otomatik kayıt (`wx.Timer.StartOnce`): son tuştan 0,8 sn sonra
- [ ] Sayfa değişirken ve pencere kapanırken beklemeden kayıt
- [ ] İlk açılışta veri klasörünü ve boş bir sayfa oluşturma

**Otomatik test:** Aşama 0 testleri yeniden geçiyor.

**Elle test**

| Yapılacak | Beklenen |
|---|---|
| Üç seviye iç içe sayfa ekle, programı kapat ve aç | Ağaç aynı |
| Alt sayfası olan sayfayı sil, "Hayır" de | Hiçbir şey silinmez |
| Aynısını "Evet" ile yap | Sayfa ve altındakiler gider, başka bir sayfa açılır |
| Bütün sayfaları sil | Program çökmez, yeni sayfa eklenebilir |
| Sayfa adını boş bırak | Ağaçta "Adsız" görünür |

Sonra A ile birlikte: `PLAN.md` bölüm 7, Aşama 1. Geçici metin kutusu yerine `Editor` bu aşamada takılır.

## Aşama 2: Arama, sayfa taşıma, hatalar

- [ ] `fold()`: `İ`, `I`, `ı` harflerini `i` yapar, kalanı küçültür. Python'un `lower()` metodu tek başına Türkçe aramada yetmez
- [ ] `search`: `fold`'u `create_function` ile SQLite'a tanıtın, `instr` ile arayın. Hiç bloğu olmayan sayfada `text` NULL gelir ve `fold` hata verir; `coalesce(text, '')` kullanın
- [ ] Aramadan önce bekleyen kaydı yazma
- [ ] Sonuç listesi; tıklayınca sayfa açılır
- [ ] Ağaçta sürükleyerek sayfa taşıma
- [ ] Kayıt hatasında mesaj; yazı ekranda kalır ve yeniden denenir. Bağlantıyı `timeout=1` ile açın, yoksa kilitli dosyada pencere 5 saniye donar

**Otomatik test**

| Test | Beklenen |
|---|---|
| `test_search` | "ısı" → "ISI", "istanbul" → "İstanbul", "%50" düz yazı gibi aranır; boş arama sonuç vermez; bir sayfa bir kez çıkar; bloksuz sayfa hata vermez |

**Elle test**

| Yapılacak | Beklenen |
|---|---|
| Sayfayı kendi alt sayfasının üstüne sürükle | Açıklayıcı mesaj, ağaç değişmez |
| Arama kutusunu temizle | Ağaç geri gelir |
| Veri dosyasını başka bir programda kilitle ve yaz | Mesaj çıkar, yazı kaybolmaz; kilit kalkınca kaydedilir |

Sonra A ile birlikte: Aşama 2 birleştirme testleri.

## Aşama 3: Sağlamlaştırma ve ilk paket

- [ ] Menüler: yeni sayfa, ara, geri al / yinele (`Editor.undo()` / `redo()`)
- [ ] Sunum için örnek içerik üreten küçük bir Python betiği
- [ ] README: kurulum ve çalıştırma
- [ ] PyInstaller ile ilk `.exe`. Paket sorunları sona kalmasın

**Otomatik test:** `test_document` ve `test_store` birlikte geçiyor.

**Elle test**

| Yapılacak | Beklenen |
|---|---|
| Menüdeki her komutu bir kez çalıştır | Hepsi çalışır |
| 100 sayfalık dosyayı aç | Ağaç ve arama takılmaz |
| Pencereyi küçült ve büyüt | Hiçbir parça kaybolmaz |
| README'yi boş bir klasörde adım adım uygula | Program açılır |

Sonra A ile birlikte: Aşama 3 birleştirme testleri. **Bundan sonrası ek özellik.**

## Aşama 4: Pano ve çöp kutusu

- [ ] Pano: açık sayfanın alt sayfaları üç sütunda kart olur. Yeni tablo gerekmez, sütun bilgisi `status` alanındadır
- [ ] `Store.set_status(page_id, status)`; kartı sürükleyince çağrılır
- [ ] Çöp kutusu: silme artık `trash_page` çağırır ve `deleted = 1` yapar; sayfayla birlikte **bütün alt sayfaları** işaretler
- [ ] Geri yükleme ve onaylı kalıcı silme

**Otomatik test**

| Test | Beklenen |
|---|---|
| `test_status` | Durum kaydedilir, kapatıp açınca aynı |
| `test_trash` | Silinen sayfa ve altındakiler listede ve aramada çıkmaz; geri yüklenince hepsi içeriğiyle döner; üst sayfası çöpteyse en üste gelir |
| `test_tree` | Kalıcı silmede alt sayfalar ve bloklar da gider |

**Elle test**

| Yapılacak | Beklenen |
|---|---|
| Kartı her sütuna sürükle, kapat ve aç | Son sütunda duruyor |
| Kartı sütunların dışına bırak | Eski yerinde kalır |
| Alt sayfası olmayan sayfada panoyu aç | Boş sütunlar ve "kart ekle" görünür |

Önce panoyu bitirin; süre kalırsa çöp kutusuna geçin.

## Sunumda size gelebilecek sorular

- Kayıt sırasında program kapanırsa ne olur?
- Neden blokları silip yeniden yazıyorsunuz?
- SQL sorgularında neden `?` kullandınız?
- İç içe sayfalar tabloda nasıl tutuluyor?
- Arama "ISI" ile "ısı"yı nasıl eşleştiriyor?
