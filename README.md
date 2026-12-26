# Notion Klon

Python, `wxPython` ve `sqlite3` ile geliştirilmiş, iç içe sayfalara ve blok tabanlı içerik yapısına sahip masaüstü not uygulaması.

## Gereksinimler

- **Python 3.11+** (`wxPython 4.4.0` Python 3.11–3.15 destekler)
- `wxPython==4.4.0` (kurulacak tek uygulama kütüphanesi; `sqlite3` ve `unittest` Python ile gelir)

## Kurulum

### macOS / Linux

```bash
git clone https://github.com/canergundas/Python-Project.git
cd Python-Project
python3 -m venv .venv
.venv/bin/python -m pip install wxPython==4.4.0
```

### Windows (PowerShell)

```powershell
git clone https://github.com/canergundas/Python-Project.git
cd Python-Project
py -3 -m venv .venv
.venv\Scripts\python -m pip install wxPython==4.4.0
```

## Çalıştırma

Varsayılan veritabanı kullanıcı klasöründe `NotionKlon/notlar.db` olarak oluşturulur:

```bash
# macOS / Linux
.venv/bin/python main.py

# Windows
.venv\Scripts\python main.py
```

Deneme veya demo için farklı bir `.db` dosyası verebilirsiniz:

```bash
.venv/bin/python demo_data.py demo.db
.venv/bin/python main.py demo.db
```

## Otomatik Testler

```bash
# macOS / Linux
.venv/bin/python -m unittest -v

# Windows
.venv\Scripts\python -m unittest -v
```

### End-to-end tests

These tests start the real program with an empty notes file, press keys, click, and check what was saved. They cover the command line, pages and writing.

```bash
python e2e               # all of them, about a minute on Linux and three on Windows
python e2e test_pages    # one file
```

- **Windows:** the tests use your real keyboard and mouse, so do not touch them until the tests end.
- **Linux:** the tests run on their own hidden screen. Install it once with `sudo apt-get install xvfb openbox`.
- The screen of every failed test is saved in `e2e/screenshots`.

GitHub Actions runs the unit tests on Windows and the end-to-end tests on Windows and Linux after every push.

## Özellikler

- **İç içe sayfalar:** Sayfa ekleme, alt sayfa ekleme, adlandırma, sürükle-bırak ile taşıma ve onaylı silme.
- **Otomatik kayıt:** Son tuştan 0,8 saniye sonra otomatik kaydeder; sayfa değiştirirken ve pencere kapanırken beklemeden kaydeder. Kilitli/hatalı kayıtta yazıyı ekranda korur ve yeniden dener.
- **Türkçe uyumlu arama:** `İ`, `I`, `ı` harflerini doğru eşleştirir (`ISI` ↔ `ısı`, `İstanbul` ↔ `istanbul`), özel karakterleri (`%50`) düz yazı gibi arar ve aramadan önce bekleyen değişiklikleri kaydeder.
- **Blok editörü:** `/` menüsü, iç içe bloklar, tablo ve görsel, yazı biçimleri ve renkler, blok seçme ve sürükleme, geri alma.
- **Veritabanı:** Bir sayfa tablo, pano, takvim, liste ya da galeri olur; alt sayfaları satırlarıdır. Özellikler, birden çok filtre ve sıralama, CSV alma ve verme.
- **Sürüm geçmişi:** Sayfanın eski hâllerini saklar ve geri getirir.
- **Sayfa bağlantıları:** `[[` ile başka sayfaya bağlantı; ad değişince bozulmaz.
- **Sayfa görünüşü:** Simge, kapak, yazı tipi, tam genişlik; açık ve koyu tema (`Ctrl/⌘+Shift+L`).
- **Günlük yedek:** Not dosyasının yanındaki `notlar-yedek` klasöründe son 7 gün.
- **Markdown:** Sayfayı `.md` olarak dışa ve içe aktarma.
- **Çöp Kutusu:** Silinen sayfalar alt sayfalarıyla birlikte çöp kutusuna taşınır; geri yüklenebilir (üst sayfası çöpteyse en üste gelir) veya onayla kalıcı olarak silinebilir.
- **Kısayollar:** Yeni sayfa (`Ctrl/⌘+N`), alt sayfa (`Ctrl/⌘+Shift+N`), ara (`Ctrl/⌘+K`), geri al (`Ctrl/⌘+Z`), yinele (`Ctrl/⌘+Shift+Z`), geri ve ileri (`Alt+←`, `Alt+→`), kenar çubuğu (`Ctrl/⌘+\`).

## Paketleme (PyInstaller)

PyInstaller yalnızca paketlerken kurulur:

```bash
.venv/bin/python -m pip install pyinstaller
```

### Windows (`.exe`)

Hazır paket depoda: [`NotionKlon.exe`](https://github.com/canergundas/Python-Project/raw/main/NotionKlon.exe). Python kurmadan açılır. İmzasız olduğu için Windows uyarı gösterebilir. Kod değişince kendiliğinden yenilenmez; yeniden üretmek için:

```powershell
.venv\Scripts\pyinstaller --onefile --windowed --name NotionKlon main.py
```

Çıktı `dist\NotionKlon.exe` olarak üretilir.

### macOS (`.app`)

```bash
.venv/bin/pyinstaller --onedir --windowed --name NotionKlon main.py
```

Çıktı `dist/NotionKlon.app` olarak üretilir.

## Bilinen Sınırlar

- Bloklar bütün olarak seçilir; seçim bir bloğun ortasından başlayıp diğerinin ortasında bitemez, çünkü her blok ayrı bir metin kutusudur.
