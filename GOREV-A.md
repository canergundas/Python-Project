# A kısmı: Editör

Önce `PLAN.md` dosyasını okuyun; sözleşme ve ortak testler orada.

**Sorumluluk:** Yazı yazılan her şey. Blokların mantığı, görünümü, klavye ve odak.

**Dosyalar:** `core/document.py`, `core/markdown.py`, `ui/editor.py`, `ui/block_row.py`, `tests/test_document.py`, `tests/test_markdown.py`

**B'yi beklemeden çalışma:** `ui/editor.py` sonuna, örnek bloklarla tek başına pencere açan bir `if __name__ == "__main__":` bölümü koyun. Çalıştırmak için:

```powershell
.venv\Scripts\python -m ui.editor
```

Kendi otomatik testleriniz:

```powershell
.venv\Scripts\python -m unittest tests.test_document
```

## Aşama 0: Editör denemesi

Projenin en riskli parçası. Yalnızca metin blokları, kayıt yok. Kod geçici olabilir.

- [ ] Kaydırılabilir panel (`ScrolledPanel`) içinde alt alta `ExpandoTextCtrl` kutuları
- [ ] Enter ve satır başında Backspace (`EVT_KEY_DOWN`, `GetInsertionPoint`)
- [ ] Yukarı/aşağı ok ile bloklar arası geçiş

**Elle test**

| Yapılacak | Beklenen |
|---|---|
| "merhaba" yaz, "mer"den sonra Enter | "mer" ve "haba"; imleç "haba"nın başında |
| "haba"nın başında Backspace | "merhaba"; imleç "mer"den sonra |
| Üç satıra taşan yazıda yukarı/aşağı ok | Önce kendi satırlarında gezer, sonra komşu bloğa geçer |
| Uzun paragraf yapıştır | Kutu büyür, içinde kaydırma çubuğu çıkmaz |
| 200 blokla kaydır ve yaz | Gözle görülür takılma yok |
| "ğüşıöçİ" yaz | Harfler doğru |

**Karar noktası:** Test geçmezse önce her blokta `RichTextCtrl` deneyin. O da olmazsa sayfa tek bir `RichTextCtrl` olur ve sürükleme kapsamdan çıkar. Bu karar sözleşmeyi değiştirir, B ile birlikte verin.

## Aşama 1: Document ve gerçek editör

- [ ] `Document`: `set_text`, `split`, `merge_up` ve geri alma altyapısı
- [ ] `BlockRow`: tutamak, işaret alanı, metin kutusu
- [ ] `Editor.show(document)` ve her değişiklikte `on_change()`
- [ ] Yalnızca değişen satırları yenileme; bütün sayfayı baştan kurmama

**Otomatik test**

| Test | Beklenen |
|---|---|
| `test_split` | "merhaba" 0, 3 ve 7. konumdan bölünür: `""+"merhaba"`, `"mer"+"haba"`, `"merhaba"+""` |
| `test_split_types` | Başlıktan sonra metin gelir; işaretli yapılacaktan sonra işaretsiz yapılacak; boş madde metne döner; kod bloğunda yeni satır |
| `test_merge` | "ab" + "cd" → "abcd", imleç 2; ilk metin bloğunda `None`; başlıkta önce metne döner |

**Elle test**

| Yapılacak | Beklenen |
|---|---|
| Fareye dokunmadan 10 satırlık not yaz ve düzelt | İmleç hiç kaybolmuyor |
| İlk bloğun başında Backspace | Hiçbir şey olmuyor, hata yok |
| Seçili yazı varken Enter | Seçili kısım silinir, blok oradan bölünür |

Sonra B ile birlikte: `PLAN.md` bölüm 7, Aşama 1.

## Aşama 2: Blok türleri

- [ ] 8 türün görünümü; numaralı listede sayı `Document.number` ile
- [ ] Boş blokta "/" menüsü, yazdıkça süzülür; ok tuşları, Enter ve Esc çalışır
- [ ] Kısayollar: `# `, `## `, `- `, `1. `, `[] `, `> `
- [ ] Kod bloğunda Enter yeni satır açar, Ctrl+Enter bloktan çıkar

**Otomatik test**

| Test | Beklenen |
|---|---|
| `test_shortcut_number` | "# Başlık" → başlık 1, "#etiket" değişmez; araya metin giren numaralı liste 1'den başlar |

**Elle test**

| Yapılacak | Beklenen |
|---|---|
| Yazılı bir bloğu her türe sırayla çevir | Yazı ve imleç korunuyor |
| "/baş" yaz, Enter | Blok başlık olur, "/baş" yazısı kalmaz |
| "/" yaz, Esc | Menü kapanır, "/" yazı olarak kalır |
| "1/2" yaz | Menü açılmaz |
| Yapılacak kutusunu işaretle | İşaret görünür, yazı değişmez |

Sonra B ile birlikte: Aşama 2 birleştirme testleri.

## Aşama 3: Taşıma ve geri alma

- [ ] Alt+Yukarı / Alt+Aşağı; bu bitince tutamakla sürükleme
- [ ] Ctrl+Z / Ctrl+Y. Metin kutusunun kendi geri almasını engelleyin, yoksa ikisi çakışır
- [ ] `Document.end_typing()`; `MainFrame` yazma duraklayınca çağırır, böylece bütün paragraf tek seferde geri alınmaz
- [ ] `Editor.undo()` / `redo()`; B'nin menüsü bunları çağırır

**Otomatik test**

| Test | Beklenen |
|---|---|
| `test_move` | a, b, c içinde ilk blok sona taşınır: b, c, a; sınır dışına taşıma hiçbir şey yapmaz |
| `test_undo` | Yaz ve böl, iki kez geri al: baştaki hâl; iki kez yinele: son hâl; geri aldıktan sonra yazınca yineleme silinir |

**Elle test**

| Yapılacak | Beklenen |
|---|---|
| İlk bloğu yukarı, son bloğu aşağı taşı | Hiçbir şey olmaz |
| Bloğu ekran dışındaki bir yere sürükle | Sayfa kayar ya da blok yerinde kalır; kaybolmaz |
| Yaz, böl, tür değiştir, taşı; dört kez Ctrl+Z | Sırayla geri döner |

Sonra B ile birlikte: Aşama 3 birleştirme testleri. **Bundan sonrası ek özellik.**

## Aşama 4: Markdown ve koyu tema

- [ ] `core/markdown.py`: `to_markdown(title, blocks)` metin döndürür
- [ ] Koyu tema: renkler tek bir yerde; editör satırları seçilen temayı kullanır

**Otomatik test** (`tests/test_markdown.py`)

| Test | Beklenen |
|---|---|
| `test_all_types` | `# `, `## `, `- `, `1. `, `- [x] `, `> ` ve üç ters tırnaklı kod doğru üretilir |
| `test_empty` | Boş sayfada yalnızca başlık çıkar, hata yok |

**Elle test**

| Yapılacak | Beklenen |
|---|---|
| Dışa aktarılan dosyayı VS Code önizlemesinde aç | Türler ve Türkçe harfler doğru |
| Temayı değiştir | Açık sayfada her yazı okunuyor |

## Sunumda size gelebilecek sorular

- Enter'a basınca hangi fonksiyonlar sırayla çalışıyor?
- Geri alma bellekte ne tutuyor, neden kopya alıyorsunuz?
- Blok mantığı neden arayüzden ayrı?
- Yukarı ok önceki bloğa ne zaman geçiyor, bunu nasıl anlıyorsunuz?
