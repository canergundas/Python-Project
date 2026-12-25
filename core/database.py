"""Veritabanı olan bir sayfanın özellikleri, satırları ve görünüm ayarları. Arayüzü bilmez.

Satırlar o sayfanın alt sayfalarıdır. Her değer yazı olarak saklanır; boş yazı "değer yok" demektir.
"""
import json
import re
from dataclasses import asdict, dataclass
from datetime import datetime

from core.links import fold

TYPES = ("text", "number", "select", "date", "checkbox")
VIEWS = ("table", "list", "board")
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
    options: list = None    # yalnızca select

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
    filter: tuple = None    # (özellik numarası, işlem, değer)
    sort: tuple = None      # (özellik numarası, azalan mı)
    group: int = None       # panonun sütunlarını veren select özelliği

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
        for name in ("filter", "sort"):
            data[name] = tuple(data[name]) if data[name] else None
        return cls(**data)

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
        selects = [p for p in self.properties if p.type == "select"]
        return next((p for p in selects if p.id == self.group), selects[0] if selects else None)

    def matches(self, row):
        property = self.filter and self.property(self.filter[0])
        if not property:    # filtre yok ya da özelliği silinmiş
            return True
        _, operator, wanted = self.filter
        stored = row.value(property.id)
        if operator == "is empty":
            return not stored
        if operator == "is not empty":
            return bool(stored)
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
        """Filtreden geçen satırlar, sıralanmış olarak. Boş değerler her iki yönde de sonda kalır."""
        rows = [row for row in rows if self.matches(row)]
        property = self.sort and self.property(self.sort[0])
        if not property:
            return rows
        # İşaretsiz kutu boş sayılmaz, yoksa iki yön de aynı görünürdü.
        check = property.type == "checkbox"
        filled = [row for row in rows if check or row.value(property.id)]
        empty = [row for row in rows if not (check or row.value(property.id))]
        filled.sort(key=lambda row: sort_key(property, row.value(property.id)), reverse=self.sort[1])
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
        if database.filter and database.filter[0] == property_id:
            database.filter = None
        if database.sort and database.sort[0] == property_id:
            database.sort = None
        if database.group == property_id:
            database.group = None
        with self.db:
            self.db.execute("DELETE FROM value WHERE database_id = ? AND property_id = ?", (page_id, property_id))
            self.save(page_id, database)

    def rename_option(self, page_id, database, property_id, old, new):
        """new zaten varsa iki seçenek birleşir."""
        property = database.property(property_id)
        property.options = list(dict.fromkeys(new if option == old else option for option in property.options))
        if database.filter and database.filter[0] == property_id and database.filter[2] == old:
            database.filter = (property_id, database.filter[1], new)
        with self.db:
            self.db.execute(
                "UPDATE value SET value = ? WHERE database_id = ? AND property_id = ? AND value = ?",
                (new, page_id, property_id, old))
            self.save(page_id, database)
