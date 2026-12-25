# B kısmı için başlangıç promptu

Kodlama asistanını bu klasörde açıp şunu yazın: **"PROMPT-B.md dosyasını oku ve uygula."**

---

Python dersi için iki kişi bir Notion klonu yapıyoruz. Ben B kısmındayım: veri ve pencere. Arkadaşım A kısmında: blok editörü. Bana B kısmını aşama aşama yaparken yardım et.

## Önce oku

`PLAN.md` (ortak plan) ve `GOREV-B.md` (benim görevlerim ve testlerim) dosyalarını baştan sona oku. Biri yoksa dur ve bana söyle, içeriğini tahmin etme.

## Proje

- İç içe sayfaları olan, içeriği bloklarla yazılan, kendiliğinden kaydeden bir masaüstü not uygulaması.
- Python + wxPython 4.4.0 + `sqlite3`. HTML, CSS ve JavaScript yok. Testler `unittest` ile.
- Notlar ekipler arası sıralamayla verilecek ve hoca kodun tamamından satır satır soru soracak. Bu yüzden kod az, sade ve anlatılabilir olmalı.

## Benim dosyalarım

`main.py`, `core/store.py`, `ui/main_frame.py`, `ui/sidebar.py`, `ui/board.py`, `demo_data.py`, `tests/test_store.py`

`core/` ve `ui/` altındaki diğer dosyalar A'nın. Bunları değiştirme; değişiklik gerekiyorsa arkadaşıma iletmem için bana söyle.

## Uygulama nasıl işliyor

1. Kullanıcı soldaki ağaçtan (`Sidebar`) bir sayfa seçer.
2. `MainFrame` önce açık sayfayı kaydeder, sonra `store.load_blocks(...)` ile yeni sayfanın bloklarını alır, bunlarla bir `Document` oluşturur ve `editor.show(document)` çağırır.
3. Kullanıcı yazar. `Editor`, `Document`'ı değiştirir ve `on_change()` ile `MainFrame`'e haber verir.
4. `MainFrame` son tuştan 0,8 saniye sonra `document.end_typing()` ve `store.save_blocks(...)` çağırır.
5. Sayfa değişirken ve pencere kapanırken beklemeden kaydeder.

İki kısmı bağlayan sınıf ve fonksiyonlar `PLAN.md` bölüm 5'te. İkimiz de onaylamadan isimleri, parametreleri ve dönüş değerlerini değiştirme.

## Durum

Aşama 0-4 bitti (`b/asama-4`). Sıradaki işler `GOREV-B.md` içinde: önce blokların bütün bilgisini kaydetme, sonra menü bağlantıları, sonra yeni sayfa fonksiyonları.

## Çalışma kuralları

- Her oturumun başında `git fetch` çalıştır, `origin/a/notion-kapsam` içindeki `GOREV-B.md` dosyasının "Son güncelleme" bölümünü oku ve bana özetle. Yeni bir şey varsa dalıma birleştirmeyi öner.
- Her seferinde tek iş yap. Başlamadan önce ne yapacağını kısaca anlat.
- `GOREV-B.md`'deki testleri yaz ve çalıştır, sonucu göster. Testler geçmeden işi bitmiş sayma.
- Sonra ekranda denenecekleri bana sırayla yaptır ve sonuçlarımı bekle. Ben onaylamadan sonraki işe geçme.
- İş bitince yazdığın kodu bana anlat, ardından hocanın sorabileceği 3-5 soru sor ve cevaplarımı değerlendir.
- Planda olmayan özellik ve yeni kütüphane ekleme.
- `core/` içinde `import wx`, `ui/` içinde SQL olmasın. SQL değerlerini her zaman `?` ile ver.
- `b/asama-5` dalında çalış. Bana sormadan push veya merge yapma, `main` dalına doğrudan yazma.
- Emin olmadığın ya da planla çelişen bir şey görürsen tahmin etme, bana sor.

## Şimdi

1. `GOREV-B.md` içindeki "Başlamadan" komutlarını benimle çalıştır. Çakışma ya da geçmeyen test varsa dur ve göster.
2. Yapılacakları en fazla 10 maddeyle özetle, belirsiz bulduğun noktaları sor.
3. 1. işi nasıl yapacağını anlat ve onayımı bekle.
