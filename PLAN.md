# Notion klonu: ortak plan

İki kişilik sürüm · Python + wxPython + SQLite · 24 Aralık 2026

**Hedef:** İç içe sayfaları olan, içeriği bloklarla yazılan ve kendiliğinden kaydeden bir masaüstü not uygulaması.

Bu dosya iki kişinin de okuyacağı ortak kısımdır. Görevler ve testler iki ayrı dosyada:

- **A kısmı, Editör:** `GOREV-A.md`
- **B kısmı, Veri ve pencere:** `GOREV-B.md`

## 1. Masaüstü mü, web mi?

**Karar: masaüstü, wxPython.** Web bu proje için daha verimli değil.

| | wxPython masaüstü | Python ile web (NiceGUI, Reflex, Flask) |
|---|---|---|
| Blok editörü | Enter, Backspace ve imleç Python'da yönetilir | Bunlar tarayıcıda olur; imleç ve tuş kontrolü için JavaScript gerekir |
| Python oranı | Uygulama kodunun tamamı | Editör kısmı JavaScript'e kayar |
| Hocanın önerisi | Uyuyor | Uymuyor |
| Satır satır anlatım | Tek dil, tek program | Tarayıcı, sunucu ve aradaki iletişim de anlatılır |
| Görünüm | Daha sade | Daha kolay güzelleşir |

Web'in tek belirgin üstünlüğü görünüm. Karşılığında projenin en önemli parçası Python'dan çıkardı.

## 2. Kapsam

Bundan sonrası için: [GELISTIRME.md](GELISTIRME.md). Notion'un özelliklerinin tam listesi, hangilerini yaptığımız ve yapmayacaklarımız: [KAPSAM.md](KAPSAM.md). Bölüm 1-3 A'nın, Bölüm 4 B'nin işi. Bölüm 5'i (veritabanı) A yazdı, pencereye B bağlar.

## 3. Kullanılan araçlar

| İş | Araç | Kaynak |
|---|---|---|
| Arayüz | wxPython 4.4.0 | Kurulacak tek uygulama kütüphanesi |
| Veritabanı | `sqlite3` | Python'la gelir |
| Test | `unittest` | Python'la gelir |
| `.exe` paketi | PyInstaller | Yalnızca paketlerken |

SQL yalnızca `sqlite3` için Python dosyasının içinde yazılır. HTML, CSS ve JavaScript yok.

## 4. Dosyalar ve sahipleri

```text
main.py              B    uygulamayı başlatır
core/document.py     A    blok işlemleri, geri al
core/styles.py       A    yazı biçimleri (kalın, italik...)
core/markdown.py     A    Markdown'a ve Markdown'dan çevirme
core/database.py     A    veritabanı: özellikler, filtre, sıralama
core/links.py        A    sayfa bağlantıları
core/csv_file.py     A    veritabanını CSV'ye ve CSV'den çevirme
core/table.py        A    basit tablo bloğu
core/images.py       A    sayfalardaki görseller
core/export.py       B    bütün sayfaları Markdown klasörüne yazma
core/backup.py       B    günlük yedek
core/history.py      A    sayfanın eski sürümleri
core/page_look.py    A    kapak, yazı tipi, genişlik
core/emojis.py       A    simge seçicideki emojiler ve adları
core/settings.py     A    tema, pencere ve son sayfa
core/store.py        B    veritabanı, arama
ui/editor.py         A    blokları dizer, klavye ve odak
ui/block_row.py      A    tek bloğun görünümü
ui/slash_menu.py     A    "/" ve "[[" menüsü
ui/text_box.py       A    boyu yazısına göre uzayan metin kutusu
ui/simple_table.py   A    basit tablo bloğunun hücreleri
ui/picture.py        A    görsel bloğu
ui/pictures.py       A    görsel dosyası seçme ve okuma
ui/block_menu.py     A    ⋮⋮ menüsü
ui/format_bar.py     A    yazı seçilince çıkan biçim çubuğu
ui/menu.py           A    bütün menülerin sınıfı
ui/popup.py          A    küçük açılır pencerelerin kabuğu
ui/emoji_picker.py   A    simge seçme penceresi
ui/date_picker.py    A    tarih seçme penceresi
ui/page_head.py      A    sayfanın simgesi ve kapağı
ui/database_view.py  A    veritabanı ekranı: sekmeler, menüler, pano ve liste
ui/table.py          A    veritabanının tablo görünümü
ui/calendar_view.py  A    takvim görünümü
ui/gallery.py        A    galeri görünümü
ui/properties.py     A    satır sayfasında ad altındaki özellikler
ui/options.py        A    seçim değerlerinin menüsü
ui/filter_bar.py     A    filtre ve sıralama menüleri, etiketleri
ui/history_dialog.py A    sürüm geçmişi penceresi
ui/card_list.py      A    kart çizen liste; veritabanı ve geçmiş kullanır
ui/widgets.py        A    ortak çizimler ve çerçevesiz düğme
ui/theme.py          A    açık ve koyu renkler; bütün pencereler buradan alır
ui/main_frame.py     B    ana pencere, otomatik kayıt
ui/sidebar.py        B    kenar çubuğu ve sayfa işlemleri
ui/page_list.py      B    sayfa listesi (kendi çizer): iç içe, sürükleme, ad değiştirme
ui/top_bar.py        B    sayfa yolu, yıldız, "⋯", kayıt hatası
ui/page_menu.py      B    "⋯" menüsü: geçmiş, veritabanı, Markdown
ui/result_list.py    B    arama kutulu pencerelerin ortak kabuğu ve listesi
ui/quick_find.py     B    Ctrl+K penceresi
ui/trash_dialog.py   B    çöp kutusu
ui/dialogs.py        B    menü, soru ve hata kutusu
gunluk/                   yapılanların günlük kaydı
tests/__init__.py         boş dosya, testlerin bulunması için gerekli
tests/test_document.py  test_styles.py  test_markdown.py  test_editor.py  test_history.py
tests/test_database.py  test_database_view.py  test_menu.py  test_page_look.py  test_settings.py    A
tests/test_table.py  test_images.py  test_csv_file.py  test_links.py  test_widgets.py    A
tests/test_store.py  test_page_list.py  test_main_frame.py  test_backup.py  test_export.py    B
```

**Kurallar:** Tam liste `kurallar/KURALLAR.md`. `core/` içinde `import wx` yok, `ui/` içinde SQL yok. Diğerinin dosyasında değişiklik gerekiyorsa sahibinden isteyin.

### Görünüş: Notion'un koyu teması

Renk ve ölçüler yalnızca `ui/theme.py` içinde durur; kimse kendi dosyasına renk kodu yazmaz. Piksel ölçüleri `px(8)` diye yazılır, ekran ölçeğiyle büyür. Program koyu temayla açılır.

- **Renkler** Notion'un herkese açık bir sayfasındaki renk değişkenlerinden okundu. Yazı tipi ve başlık boyutları da oradan ölçüldü. Kalan ölçüler gözle uyarlandı.
- **Windows'un çizdiği yerler** (menü, başlık çubuğu, kaydırma çubuğu): `app.SetAppearance(app.Appearance.Dark)`, pencere kurulmadan önce.

| Yer | Zemin | Yazı |
|---|---|---|
| Sayfa, üst çubuk, pano | `back` | `text`; ikincil yazı `faint` |
| Kenar çubuğu | `side`; fare üstündeyken ve seçiliyken `side_select` | `side_text`, seçiliyken `side_text_select` |
| Açılan menü ve pencereler | `popup`; seçili satır `hover` | `text`, bölüm başlığı `faint` |
| Kart | `card`, kenarı `line` | `card_text` |
| Mavi düğme, işaretli kutu | `accent` | beyaz |

## 5. Ortak sözleşme

İki kısım yalnızca buradan birbirine bağlanır. İkiniz de onaylamadan değiştirmeyin.

```python
# core/document.py  (A yazar)
@dataclass
class Block:
    type: str = "text"      # text h1 h2 h3 bullet number todo toggle quote callout code divider page image table outline
    text: str = ""
    checked: bool = False
    ...                     # girinti, renk gibi A'nın alanları; B bunları bilmek zorunda değil
    def extra(self): ...                       # type, text ve checked dışındaki her şey, tek metin (JSON)
    def load(type, text, checked, extra): ...  # satırdan blok kurar: Block.load(...)

class Document:
    def __init__(self, blocks=None): ...   # boşsa tek boş metin bloğu
    blocks: list[Block]
    def end_typing(self): ...              # yazma duraklayınca; geri alma adımını kapatır
    ...                                    # diğer işlemleri yalnızca Editor çağırır

# core/store.py  (B yazar)
class Store:
    def __init__(self, path): ...
    def pages(self): ...                   # (id, parent_id, title, status) listesi
    def add_page(self, parent_id, title): ...
    def rename_page(self, page_id, title): ...
    def move_page(self, page_id, parent_id): ...   # kendi altına ise ValueError
    def delete_page(self, page_id): ...
    def load_blocks(self, page_id): ...    # Block.load(type, text, checked, extra) listesi
    def save_blocks(self, page_id, blocks): ...
    def search(self, text): ...            # (id, title) listesi
    def set_status(self, page_id, status): ...     # Aşama 4
    def trash_page(self, page_id): ...             # Aşama 4, alt sayfalarla birlikte
    def restore_page(self, page_id): ...           # Aşama 4; üst sayfası çöpteyse en üste gelir
    def close(self): ...

# core/markdown.py  (A yazar, Aşama 4)
def to_markdown(title, blocks): ...        # metin döndürür
def from_markdown(text): ...               # Block listesi döndürür

# ui  (pencereyi B kurar, editörü A verir)
class Editor(wx.Panel):                    # A
    def __init__(self, parent, on_change): ...
    def show(self, document, title=None): ...    # title: sayfanın üstündeki büyük ad; değişince pages.set_title(title)
    def undo(self): ...                    # Document.undo + ekranı yenileme; menü bunu çağırır
    def redo(self): ...
    def set_theme(self, theme): ...        # ui/theme.py: LIGHT ya da DARK
class Sidebar(wx.Panel):                   # B
    def __init__(self, parent, store, on_open): ...
```

**Akış:** Kullanıcı yazar → `Editor` `Document`'ı değiştirir ve `on_change()` çağırır → `MainFrame` 0,8 saniye bekler → `document.end_typing()` ve `store.save_blocks(...)`.

**Veri dosyası:** Kullanıcı klasöründe `NotionKlon/notlar.db`. Programın yanına koymayın; tek dosyalık `.exe` geçici klasörden çalıştığı için notlar kaybolabilir. Denemede başka dosya vermek için: `main.py deneme.db`.

## 6. Birlikte ilerleyiş

| Aşama | A: Editör | B: Veri ve pencere | Birleşince |
|---|---|---|---|
| Hazırlık | Birlikte: repo, sanal ortam, sözleşme dosyaları | Birlikte | Boş pencere iki bilgisayarda da açılıyor |
| 0 | Editör denemesi | `Store` ve testleri | Editör yolu kesinleşiyor |
| 1 | `Document` ve gerçek editör | Pencere, sayfa ağacı, otomatik kayıt | Yazılan not kaybolmuyor |
| 2 | Blok türleri, "/" menüsü | Arama, sayfa taşıma, hata mesajları | Gerçek bir not tutulabiliyor |
| 3 | Taşıma, geri alma | Demo verisi, README, ilk `.exe` | **Teslim edilebilir sürüm** |
| 4 | Markdown, koyu tema | Pano, çöp kutusu | Öne çıkaranlar tamam |
| 5 | Birlikte: son test, paket, kod provası | Birlikte | Teslim |

Süre daralırsa 4. aşamadan kısın, 5. aşamayı atlamayın. Bir aşamanın testleri geçmeden sonrakine geçmeyin.

### Hazırlık (birlikte)

```powershell
git clone https://github.com/canergundas/Python-Project.git
cd Python-Project
py -3 -m venv .venv
.venv\Scripts\python -m pip install wxPython==4.4.0
```

- [ ] B'nin bilgisayarında da boş wxPython penceresi açılıyor

Herkes kendi dosyalarını bölüm 5'teki imzalarla oluşturur. `Block` hazır.

### Git düzeni

- Dallar: `a/asama-1`, `b/asama-1` gibi. `main` her zaman çalışır.
- A her gönderimde `GOREV-B.md` başındaki "Son güncelleme" bölümünü yeniler: ne değişti, B neye bakmalı, B'ye ne düşüyor.
- Aşama testleri geçince birleştirin. Birleştirmeden önce diğeri kodu okur ve kendi cümleleriyle anlatır.

## 7. Birleştirme testleri

Her aşamada iki dal birleşince **ikiniz birlikte** yaparsınız. Önce bütün otomatik testler:

```powershell
.venv\Scripts\python -m unittest
```

| Aşama | Yapılacak | Beklenen |
|---|---|---|
| 1 | Sayfa aç, üç blok yaz, 2 saniye bekle, programı kapat ve aç | Üç blok aynı sırada duruyor |
| 1 | Bir harf yaz ve hemen başka sayfaya geç, geri dön | Harf duruyor |
| 1 | Bir harf yaz ve pencereyi hemen kapat, yeniden aç | Harf duruyor |
| 2 | 8 türden birer blok yaz, kapat ve aç | Tür, işaret ve yazı aynı |
| 2 | Yeni yazdığın bir kelimeyi hemen ara | Sayfa sonuçlarda çıkıyor |
| 3 | Blok taşı, geri al, kapat ve aç | Geri alınmış hâli kayıtlı |
| 3 | `.exe` dosyasını Python'suz bilgisayarda çalıştır, not yaz, kapat ve aç | Açılıyor, not duruyor |
| 4 | Karta tıkla, içeriğini değiştir, panoya dön | Değişiklik kayıtlı, kart aynı sütunda |
| 5 | Demoyu baştan sona iki kez yap | Hata yok |

**Hata çıkarsa:** Önce hatayı gösteren bir test yazın (`core/` içindeyse), sonra düzeltin.

## 8. Son aşama: teslim ve sunum

- [ ] Bütün otomatik testler ve 1-4. aşamaların birleştirme testleri yeniden geçiyor
- [ ] README: kurulum, çalıştırma, özellikler, bilinen sınırlar
- [ ] Demonun kısa ekran kaydı (yedek)
- [ ] **Rol değişimi:** A, B'nin dosyalarını satır satır anlatır; B de A'nınkileri

Bilinen sınır: bloklar bütün olarak seçilir, ama bir seçim bir bloğun ortasından başlayıp diğerinin ortasında bitemez, çünkü her blok ayrı bir metin kutusudur. Sorulursa açıkça söyleyin.

## 9. Bu planda ne doğrulandı?

- **Çalıştırılarak:** `core/` sözleşmesinin tamamı geçici kodla yazıldı ve görev dosyalarındaki 14 otomatik testin hepsi geçti (Python 3.14). Geçici kod projede değil; siz kendi kodunuzu yazacaksınız.
- **Belgelerden:** Planda geçen wxPython bileşen ve olaylarının varlığı.
- **A kısmı:** Otomatik testlerin ve ölçümlerin sonucu günlükte (`gunluk/2026-12-25.md`).
- **Birlikte:** `a/notion-kapsam` ve `b/asama-4` geçici kopyada birleştirildi; kayıt, arama, sayfa geçişi ve pano çalıştı. Eksik olan `extra` sütunu `GOREV-B.md` 1. iş.
- **Henüz değil:** Bölüm 7'deki elle testler ve `.exe` paketi.

## 10. Ekip büyürse

| Yeni kişi | Devralacağı iş | Kimden |
|---|---|---|
| 3. | Pano ve çöp kutusu | B |
| 4. | Blok türleri ve koyu tema | A |
| 5. | Arama, Markdown, demo ve README | A ve B |
