"""The properties, rows and view settings of a page that is a database.

Knows nothing about the interface.

The rows are the page's subpages. Every value is stored as text; an empty text means "no value".
"""

import json
import re
import sqlite3
from calendar import Calendar
from dataclasses import asdict, dataclass, field
from datetime import date, datetime
from typing import Any, Self

from core.links import fold

TYPES = ("text", "number", "select", "multi_select", "date", "checkbox")
VIEWS = ("table", "list", "board", "calendar", "gallery")
# Each negative operator is the opposite of a positive one
OPPOSITES = {"is not": "is", "does not contain": "contains", "is not empty": "is empty"}
TITLE = 0  # the property id that stands for the title in filters and sorts
MONTHS = (
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
)
ALPHABET = "abcçdefgğhıijklmnoöpqrsştuüvwxyz"

SCHEMA = (
    "CREATE TABLE IF NOT EXISTS database (page_id INTEGER PRIMARY KEY REFERENCES page(id) "
    "ON DELETE CASCADE, config TEXT)",
    # database_id: if a row moves to another database, its values must not mix with the properties
    # there
    "CREATE TABLE IF NOT EXISTS value (page_id INTEGER REFERENCES page(id) ON DELETE CASCADE, "
    "database_id INTEGER REFERENCES page(id) ON DELETE CASCADE, property_id INTEGER, value TEXT, "
    "PRIMARY KEY (page_id, database_id, property_id))",
)


@dataclass
class Property:
    id: int
    name: str
    type: str = "text"
    options: list[str] = field(default_factory=list)  # only for select and multi_select


@dataclass
class Row:
    id: int
    title: str
    values: dict  # property id -> stored text

    def value(self, property_id: int) -> str:
        return self.title if property_id == TITLE else self.values.get(property_id, "")


def alphabetical(text: str) -> list[tuple[int, int]]:
    """Turkish alphabetical order, which also sorts English.

    Digits, spaces and signs come before letters.
    """
    text = text.replace("İ", "i").replace("I", "ı").lower()
    return [(1, ALPHABET.index(c)) if c in ALPHABET else (0, ord(c)) for c in text]


def parse_value(prop: Property, text: str) -> str:
    """Converts what the user typed to the text to store; ValueError if it is not valid."""
    text = text.strip()
    if prop.type == "checkbox":
        if text not in ("", "0", "1"):
            raise ValueError("A checkbox can only be checked or unchecked.")
        return "1" if text == "1" else ""
    if not text:
        return ""
    if prop.type == "number":
        if not re.fullmatch(r"[+-]?\d+([.,]\d+)?", text):
            raise ValueError(f"'{text}' is not a number.")
        return text.replace(",", ".")
    if prop.type == "date":
        digits = fold(text)
        for number, month in enumerate(MONTHS, 1):  # "5 January 2027" -> "5.1.2027"
            digits = re.sub(rf"\s+{fold(month)}\s+", f".{number}.", digits)
        for pattern in ("%d.%m.%Y", "%Y-%m-%d"):
            try:
                return datetime.strptime(digits, pattern).date().isoformat()
            except ValueError:  # not this pattern, try the next one
                continue
        raise ValueError(f"'{text}' is not a date. Example: 31.12.2026")
    if prop.type == "select" and text not in prop.options:
        raise ValueError(f"'{text}' is not one of the options.")
    # The chosen options are stored one per line, in the order of the options
    if prop.type == "multi_select":
        chosen = text.split("\n")
        for option in chosen:
            if option not in prop.options:
                raise ValueError(f"'{option}' is not one of the options.")
        return "\n".join(option for option in prop.options if option in chosen)
    return text


def show_value(prop: Property, stored: str) -> str:
    """How a stored text looks on the screen."""
    if prop.type == "checkbox":
        return "✓" if stored else ""
    if prop.type == "date" and stored:
        year, month, day = stored.split("-")
        return f"{int(day)} {MONTHS[int(month) - 1]} {year}"
    if prop.type == "multi_select":
        return stored.replace("\n", ", ")
    return stored


def sort_key(prop: Property, stored: str) -> Any:
    if prop.type == "number":
        return float(stored)
    if prop.type == "date":
        return stored  # the ISO format already sorts by date
    # Their order in the options; a deleted option goes last
    if prop.type in ("select", "multi_select"):
        options = prop.options
        return [options.index(o) if o in options else len(options) for o in stored.split("\n")]
    return alphabetical(stored)


Week = list[tuple[date, list[Row]]]  # the seven days of a week with their rows


@dataclass
class Database:
    properties: list
    view: str = "table"
    # (property id, operator, value); all of them must match
    filters: list = field(default_factory=list)
    # (property id, descending); the next one decides when rows are equal
    sorts: list = field(default_factory=list)
    group: int | None = None  # the select property that gives the columns of the board
    date: int | None = None  # the date property that the calendar uses

    @classmethod
    def new(cls) -> Self:
        status = Property(1, "Status", "select", ["To do", "In progress", "Done"])
        return cls([status, Property(2, "Date", "date")], group=1)

    def to_json(self) -> str:
        return json.dumps(asdict(self), ensure_ascii=False)

    @classmethod
    def from_json(cls, text: str) -> Self:
        data = json.loads(text)
        data["properties"] = [Property(**p) for p in data["properties"]]
        for old, new in (("filter", "filters"), ("sort", "sorts")):
            if old in data:  # old files had a single filter and a single sort
                value = data.pop(old)
                data[new] = [value] if value else []
            data[new] = [tuple(item) for item in data[new]]
        return cls(**data)

    def property(self, property_id: int) -> Property | None:
        """The property with this id (0: the title); None if it was deleted."""
        if property_id == TITLE:
            return Property(TITLE, "Name")
        return next((p for p in self.properties if p.id == property_id), None)

    def add_property(
        self, name: str, property_type: str, options: list[str] | None = None
    ) -> Property:
        new_id = max((p.id for p in self.properties), default=0) + 1
        prop = Property(new_id, name, property_type, options or [])
        self.properties.append(prop)
        return prop

    def group_property(self) -> Property | None:
        """The chosen grouping property.

        Otherwise the first select property, or None if there is none.
        """
        return self.chosen("select", self.group)

    def date_property(self) -> Property | None:
        """The property the calendar uses.

        Otherwise the first date property, or None if there is none.
        """
        return self.chosen("date", self.date)

    def chosen(self, property_type: str, property_id: int | None) -> Property | None:
        found = [p for p in self.properties if p.type == property_type]
        return next((p for p in found if p.id == property_id), found[0] if found else None)

    def matches(self, row: Row, property_id: int, operator: str, wanted: str) -> bool:
        """Does the row pass this filter?"""
        prop = self.property(property_id)
        if not prop:  # a filter whose property was deleted
            return True
        if operator in OPPOSITES:
            return not self.matches(row, property_id, OPPOSITES[operator], wanted)
        stored = row.value(prop.id)
        if operator == "is empty":
            return not stored
        if operator == "contains" and prop.type == "multi_select":
            return wanted in stored.split("\n")
        if operator == "contains":
            return fold(wanted) in fold(show_value(prop, stored))
        if not stored or not wanted:  # an empty value equals only an empty value
            return operator == "is" and stored == wanted
        if prop.type in ("number", "date"):
            left, right = sort_key(prop, stored), sort_key(prop, wanted)
        else:
            left, right = fold(stored), fold(wanted)
        if operator == "<":
            return left < right
        if operator == ">":
            return left > right
        return left == right

    def visible_rows(self, rows: list[Row]) -> list[Row]:
        """The rows that pass the filters, sorted."""
        rows = [
            row for row in rows if all(self.matches(row, *condition) for condition in self.filters)
        ]
        # Python keeps the order of equal rows, so the last sort is applied first and the most
        # important one last
        for property_id, descending in reversed(self.sorts):
            prop = self.property(property_id)
            if prop:
                rows = self.sorted_by(prop, descending, rows)
        return rows

    def sorted_by(self, prop: Property, descending: bool, rows: list[Row]) -> list[Row]:
        """Empty values stay at the end in both directions."""
        # An unchecked box does not count as empty, or both directions would look the same.
        check = prop.type == "checkbox"
        filled = [row for row in rows if check or row.value(prop.id)]
        empty = [row for row in rows if not (check or row.value(prop.id))]
        filled.sort(key=lambda row: sort_key(prop, row.value(prop.id)), reverse=descending)
        return filled + empty

    def groups(self, rows: list[Row]) -> list[tuple[str, list[Row]]]:
        """The board's columns: (option, rows).

        The last group, "", has the rows with no value or a deleted option.
        """
        prop = self.group_property()
        options = prop.options if prop else []
        result: dict[str, list[Row]] = {option: [] for option in options + [""]}
        for row in rows:
            value = row.value(prop.id) if prop else ""
            result[value if value in result else ""].append(row)
        return list(result.items())

    def month(self, rows: list[Row], year: int, month: int) -> list[Week]:
        """A calendar page: weeks that start on Monday, with (date, rows) for each day.

        Includes days of the neighboring months.
        """
        prop = self.date_property()
        days: dict[str, list[Row]] = {}
        for row in rows:
            if prop and row.value(prop.id):
                days.setdefault(row.value(prop.id), []).append(row)
        return [
            [(day, days.get(day.isoformat(), [])) for day in week]
            for week in Calendar().monthdatescalendar(year, month)
        ]


class DatabaseStore:
    def __init__(self, db: sqlite3.Connection) -> None:
        self.db = db
        with self.db:
            for sql in SCHEMA:
                self.db.execute(sql)

    def load(self, page_id: int) -> Database | None:
        row = self.db.execute(
            "SELECT config FROM database WHERE page_id = ?", (page_id,)
        ).fetchone()
        return Database.from_json(row[0]) if row else None

    def save(self, page_id: int, database: Database) -> None:
        with self.db:
            self.db.execute(
                "INSERT OR REPLACE INTO database (page_id, config) VALUES (?, ?)",
                (page_id, database.to_json()),
            )

    def remove(self, page_id: int) -> None:
        """Turns the page into a normal page; its subpages stay."""
        with self.db:
            self.db.execute("DELETE FROM value WHERE database_id = ?", (page_id,))
            self.db.execute("DELETE FROM database WHERE page_id = ?", (page_id,))

    def copy(self, copies: dict[int, int]) -> None:
        """Gives duplicated pages the database settings and values too.

        For Store.duplicate_page, which starts and ends the transaction.
        """
        for old, new in copies.items():
            self.db.execute(
                "INSERT INTO database (page_id, config) "
                "SELECT ?, config FROM database WHERE page_id = ?",
                (new, old),
            )
            values = self.db.execute(
                "SELECT database_id, property_id, value FROM value WHERE page_id = ?", (old,)
            ).fetchall()
            self.db.executemany(
                "INSERT INTO value (page_id, database_id, property_id, value) VALUES (?, ?, ?, ?)",
                [
                    (new, copies[database_id], property_id, value)
                    for database_id, property_id, value in values
                    if database_id in copies
                ],
            )

    def rows(self, page_id: int) -> list[Row]:
        found: dict[int, Row] = {}
        for row_id, title, property_id, value in self.db.execute(
            "SELECT page.id, page.title, value.property_id, value.value FROM page "
            "LEFT JOIN value ON value.page_id = page.id AND value.database_id = page.parent_id "
            "WHERE page.parent_id = ? AND page.deleted = 0 ORDER BY page.pos, page.id",
            (page_id,),
        ):
            row = found.setdefault(row_id, Row(row_id, title, {}))
            if property_id is not None:
                row.values[property_id] = value
        return list(found.values())

    def add_rows(self, page_id: int, rows: list[tuple[str, dict[int, str]]]) -> list[int]:
        """Adds many rows in one transaction and returns their ids.

        rows: list of (name, {property id: stored text}).
        """
        now = datetime.now().isoformat()
        row_ids = []
        with self.db:
            place = self.db.execute(
                "SELECT COALESCE(MAX(pos), -1) + 1 FROM page WHERE parent_id = ?", (page_id,)
            ).fetchone()[0]
            for pos, (title, values) in enumerate(rows, place):
                row_id = self.db.execute(
                    "INSERT INTO page (parent_id, title, pos, edited) VALUES (?, ?, ?, ?)",
                    (page_id, title, pos, now),
                ).lastrowid
                row_ids.append(row_id)
                self.db.executemany(
                    "INSERT INTO value (page_id, database_id, property_id, value) "
                    "VALUES (?, ?, ?, ?)",
                    [
                        (row_id, page_id, property_id, value)
                        for property_id, value in values.items()
                        if value
                    ],
                )
        return row_ids

    def previews(self, page_id: int, length: int = 200) -> dict[int, str]:
        """The previews on the gallery cards: {row id: start of the text}."""
        result: dict[int, str] = {}
        for row_id, text in self.db.execute(
            "SELECT page.id, block.text FROM page JOIN block ON block.page_id = page.id "
            "WHERE page.parent_id = ? AND page.deleted = 0 "
            "AND block.text != '' AND block.type != 'page' "
            "ORDER BY page.id, block.pos",
            (page_id,),
        ):
            old = result.get(row_id, "")
            if len(old) < length:
                result[row_id] = (old + "\n" + text).strip()[:length]
        return result

    def set_value(self, page_id: int, row_id: int, property_id: int, value: str) -> None:
        with self.db:
            if value:
                self.db.execute(
                    "INSERT OR REPLACE INTO value (page_id, database_id, property_id, value) "
                    "VALUES (?, ?, ?, ?)",
                    (row_id, page_id, property_id, value),
                )
            else:
                self.db.execute(
                    "DELETE FROM value WHERE page_id = ? AND database_id = ? AND property_id = ?",
                    (row_id, page_id, property_id),
                )

    def remove_property(self, page_id: int, database: Database, property_id: int) -> None:
        database.properties = [p for p in database.properties if p.id != property_id]
        database.filters = [f for f in database.filters if f[0] != property_id]
        database.sorts = [s for s in database.sorts if s[0] != property_id]
        if database.group == property_id:
            database.group = None
        if database.date == property_id:
            database.date = None
        with self.db:
            self.db.execute(
                "DELETE FROM value WHERE database_id = ? AND property_id = ?",
                (page_id, property_id),
            )
            self.save(page_id, database)

    def rename_option(
        self, page_id: int, database: Database, property_id: int, old: str, new: str
    ) -> None:
        """If new already exists, the two options are merged."""
        prop = database.property(property_id)
        prop.options = list(
            dict.fromkeys(new if option == old else option for option in prop.options)
        )
        database.filters = [
            (p, operator, new) if (p, value) == (property_id, old) else (p, operator, value)
            for p, operator, value in database.filters
        ]
        with self.db:
            found = self.db.execute(
                "SELECT page_id, value FROM value WHERE database_id = ? AND property_id = ?",
                (page_id, property_id),
            ).fetchall()
            for row_id, stored in found:
                options = [new if option == old else option for option in stored.split("\n")]
                self.db.execute(
                    "UPDATE value SET value = ? "
                    "WHERE page_id = ? AND database_id = ? AND property_id = ?",
                    ("\n".join(dict.fromkeys(options)), row_id, page_id, property_id),
                )
            self.save(page_id, database)
