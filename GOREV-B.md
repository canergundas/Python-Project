# B kısmı: Veri ve pencere

## Son güncelleme: 26 Aralık 2026

Bu bölüm A'nın her gönderiminde yenilenir. Eski kayıtlar `gunluk/` klasöründe.

**Eklenen ve değişen**

- **Senin `b/asama-5` dalın birleştirildi.** `core/store.py` ve `tests/test_store.py` olduğu gibi alındı. `main_frame.py` ve `sidebar.py` iki dalda da baştan yazıldığı için çakıştı; Notion görünüşü olan bizdeki hâli kaldı. Senin yaptığın özelliklerin (Çoğalt, favoriler, sayfa yolu, Ctrl+K, geri/ileri, sıralama) hepsi bu pencerede de var ve senin `Store` fonksiyonlarını çağırıyor
- **Çoğalt:** kopya, aslının hemen altına gelir. Veritabanı ayarlarını ve değerleri `DatabaseStore.copy` kopyalar, çünkü o tablolar `Store`'un değil
- **Sürükleyerek sıralama:** satırın üst üçte birine bırakınca senin `before_id` çalışır
- **Kenar çubuğu:** veritabanının satırları artık listede görünmüyor
- **Sayfa simgesi, kapak, yazı tipi, tam genişlik:** simge senin `Store.set_icon` ile, kalanı `core/page_look.py` ile saklanıyor
- **Açık ve koyu tema**, genişliği değişen kenar çubuğu; program kaldığı sayfayı ve ayarları hatırlıyor (`core/settings.py`)
- **Yeni bloklar:** basit tablo ve görsel. Görsel yapıştırılabiliyor, kenarından boyutlandırılıyor
- **Veritabanı:** takvim ve galeri görünümü, çoklu seçim, birden çok filtre ve sıralama, CSV alma ve verme
- **Satır sayfası:** veritabanı satırı açılınca özellikleri adının altında görünür ve oradan değişir (`ui/properties.py`). `MainFrame.property_row` hangi veritabanı olduğunu bulur
- **Tarih seçici** ve bilgi kutusunun değiştirilebilen simgesi
- **Sürüm geçmişi:** eski sürüm düz yazı değil, sayfanın kendi görünüşüyle gösteriliyor
- **Günlük yedek:** not dosyasının yanındaki `notlar-yedek` klasöründe son 7 gün
- **Menüler:** Windows menüsü yerine kendi çizdiğimiz `ui/menu.py`. `show_menu(pencere, satırlar)` ile açılır
- **Biçim çubuğu:** yazı seçilince üstünde çıkar (`ui/format_bar.py`). Harflere renk verilebiliyor
- **Tarihler:** "5 Ocak 2027" biçiminde

**Bakman gerekenler**

| Dosya | Neye bak |
|---|---|
| `ui/main_frame.py`, `ui/sidebar.py` | Senin dosyaların; hocaya sen anlatacaksın. Aşağıda "Pencere nasıl işliyor" bölümünden başla |
| `ui/sidebar.py`, `copy_page` | `duplicate_page` ve `move_page` fonksiyonlarını birlikte kullanan yer |
| `ui/menu.py` | Bütün menülerin tek sınıfı |
| `main.py` | Yedek ve kullanılmayan görselleri silme burada, pencere açılmadan önce |
| `KAPSAM.md` | Notion'dan kalan farklar |
| `GELISTIRME.md` | Bundan sonra yapılabilecekler, sırasıyla |

**Sana düşen**

- Yeni işe `a/notion-kapsam` dalından başla. `main_frame.py` ve `sidebar.py` içinde büyük değişiklik yapma; görünüşü A sürdürüyor, yoksa yine çakışır
- `Store.is_favorite` ve `Store.page_path` pencerede kullanılmıyor (`PageList.favorites` ve `PageList.path` aynı işi bellekten yapıyor). Kalabilir ya da silinebilir

**Denenmeyen:** Mac. `.exe` paketi, Python kurulu olmayan bilgisayarda. Windows'ta görünüşün kalanı (liste `GOREV-A.md` içinde). Gerçek fare ve klavyeyle uzun kullanım.

## Pencere nasıl işliyor

`MainFrame` ortadaki yöneticidir; diğer parçalar birbirini değil onu çağırır.

1. **Açılış:** `Store` açılır, `Sidebar` ve sağdaki ekranlar kurulur, `open_page` bir sayfa açar.
2. **Sayfa açma (`open_page`):** önce eski sayfa kaydedilir (`save_now`), sonra yeni sayfanın blokları okunur. `current_page_id` ancak okuma başarılı olunca değişir; yoksa eski yazı yeni sayfanın üstüne kaydedilirdi.
3. **Hangi ekran:** `_show_view` üç ekrandan birini gösterir: `editor`, `database_view` ya da hiç sayfa yokken `empty`.
4. **Kayıt:** her değişiklik `on_editor_change` çağırır, o da 0,8 saniyelik sayacı baştan başlatır. Sayaç dolunca `save_now` çalışır. Hata olursa yazı ekranda kalır, 2 saniyede bir yeniden denenir.
5. **Kenar çubuğu:** `PageList` listeyi çizer ve tıklamaları `Sidebar`'a iletir. `Sidebar.change` her işlemde aynı sırayı izler: kaydet, `Store` işlemini yap, hata varsa söyle, listeyi yenile.
6. **Geri/ileri:** açılan sayfalar `visited` listesinde, bulunduğumuz yer `place` içinde durur.

## Kararlar

- **Tasarım:** Notion'un koyu teması. Renk ve ölçüler `ui/theme.py` içinde.
- **Masaüstü, internetsiz, tek kullanıcı.** Tam liste: `KAPSAM.md`.
- **Yazı biçimi ve renk A'nın verisi.** `Store` bunları okumadan `extra` sütununda saklar.
- **Veritabanı, sürüm geçmişi ve bağlantılar A'da.** Kendi tablolarını kendileri kurar, `Store` değişmez.

**Dosyaların:** `main.py`, `core/store.py`, `ui/main_frame.py`, `ui/sidebar.py`, `demo_data.py`, `tests/test_store.py`

## Sunumda size gelebilecek sorular

- Kayıt sırasında program kapanırsa ne olur?
- Neden blokları silip yeniden yazıyorsunuz?
- SQL sorgularında neden `?` kullandınız?
- İç içe sayfalar tabloda nasıl tutuluyor?
- Sayfa çoğaltılırken alt sayfalar nasıl kopyalanıyor, yarıda kesilirse ne olur?
- `deleted` neden 0, 1 ve 2 değerlerini alıyor?
- Arama "ISI" ile "ısı"yı nasıl eşleştiriyor?
- `extra` neden ayrı sütunlar değil de tek metin? Eski dosyalar nasıl açılıyor?
