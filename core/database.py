"""Veritabanı olan bir sayfanın özellikleri, satırları ve görünüm ayarları. Arayüzü bilmez.

Satırlar o sayfanın alt sayfalarıdır. Her değer yazı olarak saklanır; boş yazı "değer yok" demektir.
"""
import json
import re
from calendar import Calendar
from dataclasses import asdict, dataclass, field
from datetime import datetime

from core.links import fold

TYPES = ("text", "number", "select", "multi_select", "date", "checkbox")
VIEWS = ("table", "list", "board", "calendar", "gallery")
# Olumsuz işlemler, olumlusunun tersidir
OPPOSITES = {"is not": "is", "does not contain": "contains", "is not empty": "is empty"}
TITLE = 0    # filtre ve sıralamada başlığın özellik numarası
MONTHS = ("Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık")
ALPHABET = "abcçdefgğhıijklmnoöpqrsştuüvwxyz"

SCHEMA = (
    "CREATE TABLE IF NOT EXISTS database (page_id INTEGER PRIMARY KEY REFERENCES page(id) ON DELETE CASCADE, config TEXT)",
    # database_id: satır başka bir veritabanına taşınırsa değerleri oradaki özelliklere karışmasın
    "CREATE TABLE IF NOT EXISTS value (page_id INTEGER REFERENCES page(id) ON DELETE CASCADE, "
    "database_id INTEGER REFERENCES page(id) ON DELETE CASCADE, property_id INTEGER, value TEXT, "
    "PRIMARY KEY (page_id, database_id, property_id))",
)


@dataclass
class Property:
    id: int
    name: str
    type: str = "text"
    options: list = None    # yalnızca select ve multi_select

    def __post_init__(self):
        self.options = self.options or []


@dataclass
class Row:
    id: int
    title: str
    values: dict    # özellik numarası -> saklanan yazı

    def value(self, property_id):
        return self.title if property_id == TITLE else self.values.get(property_id, "")


def alphabetical(text):
    """Türkçe alfabe sırası. Harf olmayanlar (rakam, boşluk) harflerden önce gelir."""
    text = text.replace("İ", "i").replace("I", "ı").lower()
    return [(1, ALPHABET.index(c)) if c in ALPHABET else (0, ord(c)) for c in text]


def parse_value(property, text):
    """Kullanıcının yazdığını saklanacak yazıya çevirir; geçersizse ValueError."""
    text = text.strip()
    if property.type == "checkbox":
        if text not in ("", "0", "1"):
            raise ValueError("Onay kutusu yalnızca işaretli ya da işaretsiz olabilir.")
        return "1" if text == "1" else ""
    if not text:
        return ""
    if property.type == "number":
        if not re.fullmatch(r"[+-]?\d+([.,]\d+)?", text):
            raise ValueError(f"'{text}' bir sayı değil.")
        return text.replace(",", ".")
    if property.type == "date":
        digits = fold(text)
        for number, month in enumerate(MONTHS, 1):    # "5 Ocak 2027" -> "5.1.2027"
            digits = re.sub(rf"\s+{fold(month)}\s+", f".{number}.", digits)
        for pattern in ("%d.%m.%Y", "%Y-%m-%d"):
            try:
                return datetime.strptime(digits, pattern).date().isoformat()
            except ValueError:
                pass
        raise ValueError(f"'{text}' bir tarih değil. Örnek: 31.12.2026")
    if property.type == "select" and text not in property.options:
        raise ValueError(f"'{text}' seçenekler arasında yok.")
    if property.type == "multi_select":    # seçilenler alt alta yazılır, sıraları seçeneklerin sırasıdır
        chosen = text.split("\n")
        for option in chosen:
            if option not in property.options:
                raise ValueError(f"'{option}' seçenekler arasında yok.")
        return "\n".join(option for option in property.options if option in chosen)
    return text


def show_value(property, stored):
    """Saklanan yazının ekranda görünen hali."""
    if property.type == "checkbox":
        return "✓" if stored else ""
    if property.type == "number":
        return stored.replace(".", ",")
    if property.type == "date" and stored:
        year, month, day = stored.split("-")
        return f"{int(day)} {MONTHS[int(month) - 1]} {year}"
    if property.type == "multi_select":
        return stored.replace("\n", ", ")
    return stored


def sort_key(property, stored):
    if property.type == "number":
        return float(stored)
    if property.type == "date":
        return stored    # ISO yazımı zaten tarih sırasındadır
    return alphabetical(stored)


@dataclass
class Database:
    properties: list
    view: str = "table"
    filters: list = field(default_factory=list)    # (özellik numarası, işlem, değer); hepsi sağlanmalı
    sorts: list = field(default_factory=list)      # (özellik numarası, azalan mı); önce ilki, eşitlikte sonraki
    group: int = None       # panonun sütunlarını veren select özelliği
    date: int = None        # takvimin kullandığı date özelliği

    @classmethod
    def new(cls):
        status = Property(1, "Durum", "select", ["Yapılacak", "Sürüyor", "Bitti"])
        return cls([status, Property(2, "Tarih", "date")], group=1)

    def to_json(self):
        return json.dumps(asdict(self), ensure_ascii=False)

    @classmethod
    def from_json(cls, text):
        data = json.loads(text)
        data["properties"] = [Property(**p) for p in data["properties"]]
        for old, new in (("filter", "filters"), ("sort", "sorts")):
            if old in data:    # eski dosyada tek filtre ve tek sıralama vardı
                value = data.pop(old)
                data[new] = [value] if value else []
            data[new] = [tuple(item) for item in data[new]]
        return cls(**data)

    # Tek filtre ve tek sıralama kullanan arayüz için; arayüz listelere geçince silinecek

    @property
    def filter(self):
        return self.filters[0] if self.filters else None

    @filter.setter
    def filter(self, value):
        self.filters = [value] if value else []

    @property
    def sort(self):
        return self.sorts[0] if self.sorts else None

    @sort.setter
    def sort(self, value):
        self.sorts = [value] if value else []

    def property(self, property_id):
        """Numaradaki özellik (0: başlık); silinmişse None."""
        if property_id == TITLE:
            return Property(TITLE, "Ad")
        return next((p for p in self.properties if p.id == property_id), None)

    def add_property(self, name, type, options=None):
        property = Property(max((p.id for p in self.properties), default=0) + 1, name, type, options)
        self.properties.append(property)
        return property

    def group_property(self):
        """Seçili gruplama özelliği; yoksa ilk select özelliği, o da yoksa None."""
        return self.chosen("select", self.group)

    def date_property(self):
        """Takvimin kullandığı özellik; seçilmemişse ilk date özelliği, o da yoksa None."""
        return self.chosen("date", self.date)

    def chosen(self, type, property_id):
        found = [p for p in self.properties if p.type == type]
        return next((p for p in found if p.id == property_id), found[0] if found else None)

    def matches(self, row, property_id, operator, wanted):
        """Satır bir filtreden geçiyor mu?"""
        property = self.property(property_id)
        if not property:    # özelliği silinmiş filtre
            return True
        if operator in OPPOSITES:
            return not self.matches(row, property_id, OPPOSITES[operator], wanted)
        stored = row.value(property.id)
        if operator == "is empty":
            return not stored
        if operator == "contains" and property.type == "multi_select":
            return wanted in stored.split("\n")
        if operator == "contains":
            return fold(wanted) in fold(show_value(property, stored))
        if not stored or not wanted:    # boş değer yalnızca boşa eşittir
            return operator == "is" and stored == wanted
        if property.type in ("number", "date"):
            left, right = sort_key(property, stored), sort_key(property, wanted)
        else:
            left, right = fold(stored), fold(wanted)
        if operator == "<":
            return left < right
        if operator == ">":
            return left > right
        return left == right

    def visible_rows(self, rows):
        """Filtrelerden geçen satırlar, sıralanmış olarak."""
        rows = [row for row in rows if all(self.matches(row, *filter) for filter in self.filters)]
        # Python eşit satırların sırasını bozmaz; bu yüzden son ölçütten başlanır, en önemlisi en son uygulanır
        for property_id, descending in reversed(self.sorts):
            property = self.property(property_id)
            if property:
                rows = self.sorted_by(property, descending, rows)
        return rows

    def sorted_by(self, property, descending, rows):
        """Boş değerler her iki yönde de sonda kalır."""
        # İşaretsiz kutu boş sayılmaz, yoksa iki yön de aynı görünürdü.
        check = property.type == "checkbox"
        filled = [row for row in rows if check or row.value(property.id)]
        empty = [row for row in rows if not (check or row.value(property.id))]
        filled.sort(key=lambda row: sort_key(property, row.value(property.id)), reverse=descending)
        return filled + empty

    def groups(self, rows):
        """Pano sütunları: (seçenek, satırlar). Sondaki "" grubunda değeri olmayan ya da seçeneği silinmiş satırlar var."""
        property = self.group_property()
        options = property.options if property else []
        result = {option: [] for option in options + [""]}
        for row in rows:
            value = row.value(property.id) if property else ""
            result[value if value in result else ""].append(row)
        return list(result.items())

    def month(self, rows, year, month):
        """Takvim sayfası: pazartesiden başlayan haftalar, her gün (tarih, satırlar). Komşu ayların günleri de vardır."""
        property = self.date_property()
        days = {}
        for row in rows:
            if property and row.value(property.id):
                days.setdefault(row.value(property.id), []).append(row)
        return [[(day, days.get(day.isoformat(), [])) for day in week]
                for week in Calendar().monthdatescalendar(year, month)]


class DatabaseStore:
    def __init__(self, db):
        self.db = db
        with self.db:
            for sql in SCHEMA:
                self.db.execute(sql)

    def load(self, page_id):
        row = self.db.execute("SELECT config FROM database WHERE page_id = ?", (page_id,)).fetchone()
        return Database.from_json(row[0]) if row else None

    def save(self, page_id, database):
        with self.db:
            self.db.execute("INSERT OR REPLACE INTO database (page_id, config) VALUES (?, ?)", (page_id, database.to_json()))

    def remove(self, page_id):
        """Sayfayı normal sayfaya çevirir; alt sayfalar kalır."""
        with self.db:
            self.db.execute("DELETE FROM value WHERE database_id = ?", (page_id,))
            self.db.execute("DELETE FROM database WHERE page_id = ?", (page_id,))

    def copy(self, source, target):
        """Çoğaltılan sayfaya veritabanı ayarlarını ve değerleri de verir. İki sayfanın alt sayfaları aynı sıradadır."""
        database = self.load(source)
        if database:
            self.save(target, database)
        for old, new in zip(self.rows(source), self.rows(target)):
            for property_id, value in old.values.items():
                self.set_value(target, new.id, property_id, value)
            self.copy(old.id, new.id)

    def rows(self, page_id):
        found = {}
        for row_id, title, property_id, value in self.db.execute(
                "SELECT page.id, page.title, value.property_id, value.value FROM page "
                "LEFT JOIN value ON value.page_id = page.id AND value.database_id = page.parent_id "
                "WHERE page.parent_id = ? AND page.deleted = 0 ORDER BY page.pos, page.id", (page_id,)):
            row = found.setdefault(row_id, Row(row_id, title, {}))
            if property_id is not None:
                row.values[property_id] = value
        return list(found.values())

    def add_rows(self, page_id, rows):
        """Çok satırı tek işlemde ekler. rows: (ad, {özellik numarası: saklanan yazı}) listesi."""
        now = datetime.now().isoformat()
        with self.db:
            place = self.db.execute("SELECT COALESCE(MAX(pos), -1) + 1 FROM page WHERE parent_id = ?", (page_id,)).fetchone()[0]
            for pos, (title, values) in enumerate(rows, place):
                row_id = self.db.execute("INSERT INTO page (parent_id, title, pos, edited) VALUES (?, ?, ?, ?)",
                                         (page_id, title, pos, now)).lastrowid
                self.db.executemany(
                    "INSERT INTO value (page_id, database_id, property_id, value) VALUES (?, ?, ?, ?)",
                    [(row_id, page_id, property_id, value) for property_id, value in values.items() if value])

    def previews(self, page_id, length=200):
        """Galeri kartlarının ön izlemesi: {satır id: yazının başı}."""
        result = {}
        for row_id, text in self.db.execute(
                "SELECT page.id, block.text FROM page JOIN block ON block.page_id = page.id "
                "WHERE page.parent_id = ? AND page.deleted = 0 AND block.text != '' AND block.type != 'page' "
                "ORDER BY page.id, block.pos", (page_id,)):
            old = result.get(row_id, "")
            if len(old) < length:
                result[row_id] = (old + "\n" + text).strip()[:length]
        return result

    def set_value(self, page_id, row_id, property_id, value):
        with self.db:
            if value:
                self.db.execute("INSERT OR REPLACE INTO value (page_id, database_id, property_id, value) VALUES (?, ?, ?, ?)",
                                (row_id, page_id, property_id, value))
            else:
                self.db.execute("DELETE FROM value WHERE page_id = ? AND database_id = ? AND property_id = ?",
                                (row_id, page_id, property_id))

    def remove_property(self, page_id, database, property_id):
        database.properties = [p for p in database.properties if p.id != property_id]
        database.filters = [f for f in database.filters if f[0] != property_id]
        database.sorts = [s for s in database.sorts if s[0] != property_id]
        if database.group == property_id:
            database.group = None
        if database.date == property_id:
            database.date = None
        with self.db:
            self.db.execute("DELETE FROM value WHERE database_id = ? AND property_id = ?", (page_id, property_id))
            self.save(page_id, database)

    def rename_option(self, page_id, database, property_id, old, new):
        """new zaten varsa iki seçenek birleşir."""
        property = database.property(property_id)
        property.options = list(dict.fromkeys(new if option == old else option for option in property.options))
        database.filters = [(id, operator, new) if (id, value) == (property_id, old) else (id, operator, value)
                            for id, operator, value in database.filters]
        with self.db:
            found = self.db.execute("SELECT page_id, value FROM value WHERE database_id = ? AND property_id = ?",
                                    (page_id, property_id)).fetchall()
            for row_id, stored in found:
                options = [new if option == old else option for option in stored.split("\n")]
                self.db.execute("UPDATE value SET value = ? WHERE page_id = ? AND database_id = ? AND property_id = ?",
                                ("\n".join(dict.fromkeys(options)), row_id, page_id, property_id))
            self.save(page_id, database)
