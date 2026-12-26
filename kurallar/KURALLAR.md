# Kurallar

Her oturum işe başlamadan önce burayı ve `ILETISIM.md` dosyasını okur.

1. **Python ile yapılabilecek her şey Python ile yapılır.** HTML, CSS, JavaScript ve kabuk betiği yok. SQL yalnızca `sqlite3` ile veri okuyup yazmak için; hesap, metin ve JSON işleri Python'da.
2. Uygulamanın tek dış kütüphanesi wxPython. Test `unittest`, paket PyInstaller.
3. `core/` içinde `import wx`, `ui/` içinde SQL yok. SQL değerleri `?` ile verilir.
4. Kod az, sade ve satır satır anlatılabilir olur.
5. Testler geçmeden gönderilmez. `main` dalına doğrudan yazılmaz, force-push yapılmaz.
6. Commitler yalnızca `yagizcngz` adıyla, ortak yazar satırı olmadan.
7. Görev dosyalarına uzun anlatım yazılmaz; yalnızca yapılacak iş yazılır.
