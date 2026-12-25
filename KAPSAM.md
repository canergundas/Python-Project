# Notion'da ne var, biz ne yapıyoruz?

Kaynak: Notion yardım merkezi, 25 Aralık 2026'da tarayıcıda incelendi (sayfalar en altta).

**Seçim ölçütü:** Tek kişinin bilgisayarında, internetsiz, saf Python ile çalışabilen ve sunumda satır satır anlatılabilen özellikler. Durum: ✔ hazır, ◐ sırada, ✘ yapılmayacak.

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
| İç içe sayfalar, sürükleyerek taşıma, arama | `GOREV-B.md` | ◐ |
| Çöp kutusu, geri yükleme | `GOREV-B.md` | ◐ |
| Sayfa simgesi, favoriler, son açılanlar, sayfa çoğaltma | Sonra | ◐ |
| Hızlı geçiş (Ctrl+K), ileri/geri, üst sayfa yolu | Sonra | ◐ |
| `[[` ile sayfa bağlantısı ve geri bağlantılar | A yazdı, pencereye B bağlayacak | ◐ |
| Markdown içe/dışa aktarma | Dönüştürücü A'da, menü B'de | ◐ |
| Sürüm geçmişi | Son 100 sürüm, süre sınırı yok; menüye bağlaması B'de | ◐ |

## Bölüm 5: Veritabanı (A yazdı, pencereye B bağlayacak)

| Notion'daki özellik | Bizde | Durum |
|---|---|---|
| Pano görünümü | Alt sayfalar kart olur; editör tarafı hazır, pencereye bağlaması B'de | ◐ |
| Tablo ve liste görünümü | Aynı kayıtların diğer görünümleri | ◐ |
| Özellikler: metin, sayı, seçim, tarih, kutu | Bu beşi | ◐ |
| Filtre, sıralama, gruplama | Tek koşullu | ◐ |
| İlişki, rollup, formül, zaman çizelgesi, grafik | | ✘ |

## Bölüm 6: Ek bloklar (süre kalırsa)

İçindekiler `/` menüsünde ✔. Basit tablo ve görsel duruyor.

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
