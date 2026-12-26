"""Simge seçerken çıkan emojiler ve aramada kullanılan Türkçe adları."""
from core.links import fold

SECTIONS = {
    "Çalışma": """📄 sayfa belge|📝 not yazı|📚 kitaplar ders|📖 kitap okuma|📓 defter|📒 defter sarı|📋 pano liste|📁 klasör
        📌 raptiye önemli|📎 ataç|✅ tamam bitti|📅 takvim tarih|⏰ alarm saat|⏳ kum saati süre|📊 grafik|📈 artış grafik
        📉 düşüş grafik|💼 iş çanta|🎓 mezuniyet okul|🏫 okul|🎒 sırt çantası okul|🔬 bilim mikroskop|🧪 deney kimya|🧮 hesap abaküs
        📐 cetvel geometri|🔢 sayı matematik|💻 bilgisayar|📱 telefon|🔋 pil|💡 fikir ampul|🔍 arama büyüteç|🔒 kilit gizli
        🔑 anahtar|🔧 anahtar ayar|🔨 çekiç|🧰 alet çantası|🔗 bağlantı zincir|📦 kutu paket|📬 posta|📣 duyuru
        💰 para|💳 kart ödeme|🧾 fiş fatura|🛒 alışveriş sepet|🎯 hedef|🏆 kupa ödül|🥇 madalya birinci|🚀 roket başlangıç""",
    "Yüzler ve insanlar": """😀 gülen yüz|😂 kahkaha|😊 mutlu|😍 aşık|😎 havalı gözlük|🤔 düşünen|😴 uyku|😭 ağlayan
        😡 kızgın|😱 şaşkın korku|🥳 kutlama parti|🤓 çalışkan gözlük|🤖 robot|👻 hayalet|👀 göz bakış|🧠 beyin
        👍 beğeni tamam|👎 olumsuz|👏 alkış|🙏 rica teşekkür|💪 güç kas spor|👋 selam el|🤝 anlaşma el|👤 kişi
        👥 kişiler ekip|👶 bebek|👪 aile|❤ kalp sevgi|💔 kırık kalp|💬 konuşma mesaj|💤 uyku|💯 yüz tam""",
    "Doğa ve hayvanlar": """🌱 filiz bitki|🌳 ağaç|🌲 çam ağaç|🌵 kaktüs|🌸 çiçek|🌹 gül|🌻 ayçiçeği|🍀 yonca şans
        🍁 yaprak sonbahar|🌍 dünya|🌙 ay gece|⭐ yıldız|🌞 güneş|⛅ bulut hava|🌧 yağmur|⛄ kardan adam kış
        🔥 ateş|💧 su damla|🌊 dalga deniz|🌈 gökkuşağı|⚡ şimşek enerji|🐶 köpek|🐱 kedi|🐭 fare
        🐰 tavşan|🦊 tilki|🐻 ayı|🐼 panda|🦁 aslan|🐸 kurbağa|🐧 penguen|🐦 kuş
        🦉 baykuş|🦋 kelebek|🐝 arı|🐢 kaplumbağa|🐍 yılan python|🐟 balık|🐬 yunus|🐴 at""",
    "Yiyecek": """🍎 elma|🍋 limon|🍌 muz|🍉 karpuz|🍇 üzüm|🍓 çilek|🥑 avokado|🥕 havuç
        🍞 ekmek|🧀 peynir|🍳 yumurta kahvaltı|🍕 pizza|🍔 hamburger|🍜 çorba makarna|🍲 yemek tencere|🥗 salata
        🍰 pasta|🎂 doğum günü pasta|🍫 çikolata|🍪 kurabiye|☕ kahve çay|🍵 çay|🥤 içecek|🍽 tabak yemek""",
    "Gezi ve etkinlik": """🏠 ev|🏢 bina ofis|🏥 hastane sağlık|🏛 müze tarih|🏰 kale|🏖 plaj tatil|🏔 dağ|🗺 harita gezi
        🧭 pusula|🚗 araba|🚌 otobüs|🚆 tren|✈ uçak|🚢 gemi vapur|🚲 bisiklet|⛺ çadır kamp
        ⚽ futbol top|🏀 basketbol|🎾 tenis|🏊 yüzme|🏃 koşu spor|🧘 yoga|🎮 oyun|🎲 zar oyun
        ♟ satranç|🎬 film sinema|🎵 müzik nota|🎸 gitar|🎨 resim sanat|📷 fotoğraf kamera|🎁 hediye|🎉 kutlama parti""",
}


def is_emoji(text):
    """Simge seçicideki emojilerden biri mi?"""
    return any(text in emojis for _, emojis in find_emojis(""))


def find_emojis(query):
    """Adında query geçenler, bölümleriyle: [(bölüm, [emoji])]. Boş bölümler yoktur."""
    found = []
    for section, text in SECTIONS.items():
        entries = [entry.strip().split(" ", 1) for line in text.split("\n") for entry in line.split("|")]
        emojis = [emoji for emoji, names in entries if fold(query) in fold(names)]
        if emojis:
            found.append((section, emojis))
    return found
