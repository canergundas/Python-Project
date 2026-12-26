# Notion'da ne var, biz ne yapıyoruz?

Kaynak: Notion yardım merkezi, 25 Aralık 2026'da tarayıcıda incelendi (sayfalar en altta).

**Seçim ölçütü:** Tek kişinin bilgisayarında, internetsiz, saf Python ile çalışabilen ve sunumda satır satır anlatılabilen özellikler. Durum: ✔ hazır, ✘ yapılmayacak.

## Bölüm 1: Blok türleri ve iç içe yapı (A)

| Notion'daki özellik | Bizde | Durum |
|---|---|---|
| Metin, başlık 1-2, madde, numaralı, yapılacak, alıntı, kod | Aynı | ✔ |
| Başlık 3, ayraç, açılır liste (toggle), bilgi kutusu (callout) | Aynı | ✔ |
| Tab / Shift+Tab ile iç içe bloklar | Her türde, alt bloklar birlikte hareket eder | ✔ |
| Satır başı kısayolları: `*` `-` `+` `[]` `1.` `#` `##` `###` `>` `"` `---` | Notion ile aynı anlamda (`>` açılır liste, `"` alıntı) | ✔ |
| Ctrl+Shift+0…8 ile tür değiştirme | Aynı | ✔ |
| Ctrl+Enter: kutuyu işaretle, açılır listeyi aç/kapat | Aynı; kod bloğunda bloktan çıkar | ✔ |

## Bölüm 2: Blok seçme ve düzenleme (A)

| Notion'daki özellik | Bizde | Durum |
|---|---|---|
| Esc ile blok seçme, Shift+ok ile genişletme, Shift+tık | Aynı | ✔ |
| Seçili blokları silme, çoğaltma (Ctrl+D), taşıma, girintileme | Aynı | ✔ |
| Kopyala / kes / yapıştır | Bloklar Markdown olarak kopyalanır; çok satırlı yapıştırma ayrı bloklara dönüşür | ✔ |
| ⋮⋮ menüsü: türe çevir, renk, çoğalt, sil | Aynı | ✔ |
| Blok rengi ve arka planı | Aynı renk adları | ✔ |
| Seçilen kelime ve karakter sayısı | ⋮⋮ menüsünde | ✔ |
| Bloklar arasında kısmi metin seçme | Her blok ayrı metin kutusu olduğu için yok | ✘ |

## Bölüm 3: Yazı biçimi (A)

| Notion'daki özellik | Bizde | Durum |
|---|---|---|
| Kalın, italik, altı çizili, üstü çizili, satır içi kod | Ctrl+B / I / U / Shift+S / E | ✔ |
| Yazarken `**kalın**`, `*italik*`, `` `kod` ``, `~çizili~` | Aynı | ✔ |
| Web adresine tıklama | Yazıdaki adres tarayıcıda açılır | ✔ |
| Satır içi denklem, kişi ve tarih anma | | ✘ |

Markdown'da karşılığı olmayanlar dışa aktarınca kaybolur: altı çizili, renk ve liste dışındaki girinti. Program içi kopyalamada hepsi korunur.

## Bölüm 4: Sayfalar (B, birleştirmeden sonra birlikte)

| Notion'daki özellik | Bizde | Durum |
|---|---|---|
| İç içe sayfalar, sürükleyerek taşıma, arama | Aynı | ✔ |
| Çöp kutusu, geri yükleme | Aynı | ✔ |
| Favoriler, sayfa çoğaltma | Aynı | ✔ |
| Sayfa simgesi, kapanınca da hatırlanan son açılanlar, bulunan satırı gösteren arama | Aynı | ✔ |
| Yedek | Her gün bir kopya, son 7 gün (`notlar-yedek` klasörü) | ✔ |
| Kapak, yazı tipi, küçük yazı, tam genişlik, açık ve koyu tema | Aynı | ✔ |
| Hızlı geçiş (Ctrl+K), ileri/geri, üst sayfa yolu | Aynı | ✔ |
| `[[` ile sayfa bağlantısı ve geri bağlantılar | Aynı | ✔ |
| Markdown içe/dışa aktarma | "⋯" menüsünde | ✔ |
| Sürüm geçmişi | Son 100 sürüm, süre sınırı yok | ✔ |

## Bölüm 5: Veritabanı

| Notion'daki özellik | Bizde | Durum |
|---|---|---|
| Pano görünümü | Alt sayfalar kart olur | ✔ |
| Tablo ve liste görünümü | Aynı kayıtların diğer görünümleri | ✔ |
| Takvim ve galeri görünümü | Aynı | ✔ |
| Özellikler: metin, sayı, seçim, tarih, kutu | Bu beşi | ✔ |
| Çoklu seçim | Aynı | ✔ |
| Satır sayfasında özellikler, tarih seçici | Aynı | ✔ |
| Filtre, sıralama, gruplama | Aynı | ✔ |
| Birden çok filtre ve sıralama | Hepsi birden sağlanır ("ve"); "veya" yok | ✔ |
| CSV içe ve dışa aktarma | "⋯" menüsünde | ✔ |
| İlişki, rollup, formül, zaman çizelgesi, grafik | | ✘ |

## Bölüm 6: Ek bloklar (süre kalırsa)

İçindekiler `/` menüsünde ✔. Basit tablo ve görsel (dosyadan ya da panodan) ✔.

## Kalan farklar

- Görünüm ayarları (filtre, sıralama) bütün görünümlerde ortak; Notion'da her görünümün kendi ayarı var.
- Tablo sütunlarının yeri ve genişliği saklanmaz, altta toplam satırı yok.
- Özellik ve satır değişiklikleri Ctrl+Z ile geri alınmaz.
- Satır yan panelde değil, tam sayfada açılır.
- Basit tablonun hücrelerinde kalın, italik gibi biçimler yok.
- Çok büyük basit tablolar (yaklaşık 200 hücreden sonra) yavaşlar.

## Yapılmayacaklar

| Özellik | Neden |
|---|---|
| Ortak düzenleme, yorum, paylaşım, izinler, bildirim | Sunucu ve kullanıcı hesabı gerekir |
| Yapay zekâ, ajanlar, toplantı notları, web'e yayınlama | İnternet hizmeti gerekir |
| Video, ses, PDF ve web gömme | wxPython'da ağır ve platforma bağlı |
| Yan yana sütunlar | Düz blok listesini ağaca çevirir, bütün editörü zorlaştırır |
| Senkron blok, denklem, şablon düğmesi | Az kullanılır, anlatması zor |

## İncelenen sayfalar

`notion.com/help/` altında: writing-and-editing-basics, keyboard-shortcuts, what-is-a-block, customize-and-style-your-content, columns-headings-and-dividers, navigate-with-the-sidebar, create-your-first-page, intro-to-databases, views-filters-and-sorts, database-properties, boards, tables, calendars, lists, galleries, timelines, relations-and-rollups, database-templates, duplicate-delete-and-restore-content, search, create-links-and-backlinks, export-your-content, import-data-into-notion, synced-blocks, images-files-and-media, comments-mentions-and-reminders, math-equations, code-blocks.
