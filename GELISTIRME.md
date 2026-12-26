# Geliştirme planı

Klon tamamlandıktan sonra neler eklenebilir? Sıra, sunumdaki etkisine ve işin boyuna göre. Her iş bir oturumda bitecek kadar küçük tutuldu.

**Fark yaratan yanımız:** Notion çevrimdışı çalışırken veritabanının yalnızca ilk 50 satırını indirir ve alt sayfaları kendiliğinden almaz ([Notion yardım](https://www.notion.com/help/guides/working-offline-in-notion-everything-you-need-to-know)). Bizde her şey bilgisayarda, tek dosyada. Sunumda öne çıkarılacak nokta bu.

## 1. Teslimden önce

| İş | Neden | Nerede |
|---|---|---|
| Windows'ta elle deneme | Geliştirme Wine'da yapıldı; `GOREV-A.md` listesindekiler görülmedi | bütün ekranlar |
| `.exe` paketini Python'suz bilgisayarda açma | Hiç denenmedi | README, Paketleme |
| 200 bloklu sayfanın açılışını hızlandırma | Gizli parçalar artık gerekince kuruluyor: Wine'da 4,1 saniyeden 1,7 saniyeye indi. Windows 10'da eskisi 3,1-3,3 saniyeydi, yenisi ölçülmedi | `ui/editor.py`; yolu bölüm 3'te |

## 2. Küçük işler, büyük etki

| İş | Nasıl |
|---|---|
| Tablonun altında toplam, ortalama, sayı | `core/database.py` içine bir fonksiyon, `ui/table.py` altına bir satır |
| Satırı çoğaltma ve sütun gizleme | Satır menüsü ve `Property` içine bir alan |
| Sayfayı kilitleme | Salt okunur editör hazır; `page_look` tablosuna bir alan ve "⋯" menüsüne bir satır |
| Şablonlar | "Şablon" işaretli sayfayı çoğaltmak; `duplicate_page` hazır |
| Sayfa içinde bulma | Ctrl+F şu an bütün sayfalarda arıyor |
| Bugün sayfası | Tarih adlı sayfayı açar, yoksa oluşturur |

## 3. Orta boy işler

| İş | Dikkat |
|---|---|
| Uzun sayfaları hızlandırma | Her blok birkaç Windows penceresi. Önce tutamaklar pencere yerine çizilmeli, yetmezse yalnızca görünen satırlar kurulmalı |
| İlişki özelliği (iki veritabanını bağlama) | Değer olarak sayfa id'leri saklanır; toplama (rollup) bunun üstüne kurulur |
| Formül | `eval` kullanılmaz, çünkü kullanıcı yazısını program gibi çalıştırır. Dört işlem için `ast` modülüyle küçük bir hesaplayıcı yeter |
| Kod bloğunda renkli yazı | Python için standart `tokenize` modülü yeter |
| Bütün notları Markdown klasörü olarak dışa aktarma | `core/export.py` hazır; menüye bağlanacak |

## 4. Uzun vade

- **İki bilgisayar arasında eşitleme:** Açık veritabanı dosyasını OneDrive gibi bir klasöre koymak dosyayı bozabilir. Güvenli yol, her sayfanın düzenlenme zamanına bakıp sayfa sayfa eşitlemek.
- **Web sürümü:** `core/` arayüzü bilmediği için olduğu gibi kullanılabilir; `ui/` baştan yazılır.

## Yapmayın

- **Aramayı SQLite FTS5'e taşımak:** Denendi. Şimdiki arama 40.000 bloğu 0,1 saniyede tarıyor. FTS5'te "ISI" yazınca "ısı" bulunmuyor.
- **Ortak düzenleme ve yapay zekâ:** Sunucu, hesap ve internet ister; projenin çevrimdışı ve anlatılabilir olma üstünlüğünü bozar.
