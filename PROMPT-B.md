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

`main.py`, `core/store.py`, `ui/main_frame.py`, `ui/sidebar.py`, `ui/board.py`, `tests/test_store.py`

A'nın dosyaları `core/document.py`, `core/markdown.py`, `ui/editor.py`, `ui/block_row.py` ve testleri. Bunları değiştirme; değişiklik gerekiyorsa arkadaşıma iletmem için bana söyle.

## Uygulama nasıl işliyor

1. Kullanıcı soldaki ağaçtan (`Sidebar`) bir sayfa seçer.
2. `MainFrame` önce açık sayfayı kaydeder, sonra `store.load_blocks(...)` ile yeni sayfanın bloklarını alır, bunlarla bir `Document` oluşturur ve `editor.show(document)` çağırır.
3. Kullanıcı yazar. `Editor`, `Document`'ı değiştirir ve `on_change()` ile `MainFrame`'e haber verir.
4. `MainFrame` son tuştan 0,8 saniye sonra `document.end_typing()` ve `store.save_blocks(...)` çağırır.
5. Sayfa değişirken ve pencere kapanırken beklemeden kaydeder.

İki kısmı bağlayan sınıf ve fonksiyonlar `PLAN.md` bölüm 5'te. İkimiz de onaylamadan isimleri, parametreleri ve dönüş değerlerini değiştirme.

## Aşamalarım

- **0.** Store: tablolar, sayfa ve blok işlemleri, testleri
- **1.** Pencere, sayfa ağacı, otomatik kayıt
- **2.** Arama, sayfa taşıma, hata mesajları
- **3.** Menüler, demo verisi, README, ilk `.exe` (burada proje teslim edilebilir olmalı)
- **4.** Pano, sonra çöp kutusu
- **5.** A ile birlikte son test ve kod provası

## A'yı beklemeden çalışma

- Ortak hazırlığı (klasörler, `.gitignore`, `requirements.txt`, boş dosyalar) A yapacak. Repoda henüz yoksa yalnızca bana gereken klasörleri ve `tests/__init__.py` dosyasını oluştur.
- `store.py`, `core/document.py` içindeki `Block` sınıfını kullanır. Bu dosya yoksa `PLAN.md` bölüm 5'teki `Block` tanımıyla geçici olarak oluştur ve commit'e ekleme. A'nınki gelince onu kullan.
- `Editor` hazır olana kadar sağ tarafa düz bir `wx.TextCtrl` koy; her satır bir metin bloğu olsun.

## Çalışma kuralları

- Her seferinde tek aşama yap. Başlamadan önce ne yapacağını kısaca anlat.
- `GOREV-B.md`'deki otomatik testleri yaz ve çalıştır, sonucu göster. Testler geçmeden aşamayı bitmiş sayma.
- Sonra elle testleri bana sırayla yaptır ve sonuçlarımı bekle. Ben onaylamadan sonraki aşamaya geçme.
- Aşama bitince yazdığın kodu bana anlat, ardından hocanın sorabileceği 3-5 soru sor ve cevaplarımı değerlendir.
- Planda olmayan özellik ve yeni kütüphane ekleme.
- `core/` içinde `import wx`, `ui/` içinde SQL olmasın. SQL değerlerini her zaman `?` ile ver.
- `b/asama-0` gibi dallarda çalış. Bana sormadan push veya merge yapma, `main` dalına doğrudan yazma.
- Emin olmadığın ya da planla çelişen bir şey görürsen tahmin etme, bana sor.

## Şimdi

1. İki dosyayı oku ve B kısmını en fazla 10 maddeyle özetle.
2. Planda belirsiz bulduğun noktalar varsa sor.
3. Python sürümümü ve repo durumunu kontrol et. Sanal ortam (`.venv`) yoksa oluştur. wxPython 1. aşamaya kadar gerekmiyor.
4. Aşama 0'ı nasıl yapacağını anlat ve onayımı bekle.
