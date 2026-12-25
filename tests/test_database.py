"""Veritabanı modelini ve saklanmasını bellek içi sqlite ile sınar."""
import sqlite3
import unittest

from core.database import TITLE, Database, DatabaseStore, Property, Row, parse_value, show_value

PAGE = ("CREATE TABLE page (id INTEGER PRIMARY KEY, parent_id INTEGER REFERENCES page(id) ON DELETE CASCADE, "
        "title TEXT NOT NULL DEFAULT '', pos INTEGER NOT NULL DEFAULT 0, status TEXT, deleted INTEGER NOT NULL DEFAULT 0)")

TEXT = Property(1, "Not")
NUMBER = Property(2, "Sayı", "number")
DATE = Property(3, "Tarih", "date")
CHECK = Property(4, "Tamam", "checkbox")
SELECT = Property(5, "Durum", "select", ["Açık", "Kapalı"])


def database(**settings):
    return Database([TEXT, NUMBER, DATE, CHECK, SELECT], **settings)


def rows(property_id, *values):
    return [Row(i, str(i), {property_id: value} if value else {}) for i, value in enumerate(values)]


def ids(found):
    return [row.id for row in found]


class ValueTest(unittest.TestCase):
    def test_parse(self):
        for property, text, stored in (
                (TEXT, "  a  ", "a"), (NUMBER, "3,5", "3.5"), (NUMBER, "3.5", "3.5"), (NUMBER, "-10", "-10"),
                (NUMBER, " ", ""), (DATE, "31.12.2026", "2026-12-31"), (DATE, "2026-12-31", "2026-12-31"),
                (DATE, "5 Ocak 2027", "2027-01-05"), (DATE, "31 ARALIK 2026", "2026-12-31"), (DATE, "1 mayıs 2026", "2026-05-01"),
                (DATE, "1.2.2026", "2026-02-01"), (DATE, "", ""), (CHECK, "1", "1"), (CHECK, "0", ""), (CHECK, "", ""),
                (SELECT, "Açık", "Açık"), (SELECT, "", "")):
            self.assertEqual(parse_value(property, text), stored, (property.type, text))

    def test_invalid(self):
        for property, text in ((NUMBER, "abc"), (NUMBER, "nan"), (NUMBER, "1.2.3"), (DATE, "31.02.2026"),
                               (DATE, "dün"), (CHECK, "evet"), (SELECT, "Yok")):
            with self.assertRaises(ValueError, msg=text) as caught:
                parse_value(property, text)
            self.assertTrue(str(caught.exception).endswith((".", "2026")))

    def test_show(self):
        self.assertEqual(show_value(DATE, "2026-12-31"), "31 Aralık 2026")
        self.assertEqual(show_value(DATE, ""), "")
        self.assertEqual(show_value(NUMBER, "3.5"), "3,5")
        self.assertEqual((show_value(CHECK, "1"), show_value(CHECK, "")), ("✓", ""))
        self.assertEqual(show_value(TEXT, "a.b"), "a.b")


class ViewTest(unittest.TestCase):
    def check_sort(self, property_id, values, ascending):
        found = rows(property_id, *values)
        for descending in (False, True):
            result = database(sort=(property_id, descending)).visible_rows(found)
            filled = [row.values[property_id] for row in result if property_id in row.values]
            self.assertEqual(filled, ascending[::-1] if descending else ascending)
            self.assertEqual([row.values for row in result[len(filled):]], [{}] * (len(values) - len(ascending)))

    def test_sort_types(self):
        self.check_sort(2, ["10", "", "9", "-1.5"], ["-1.5", "9", "10"])
        self.check_sort(3, ["2026-02-01", "", "2025-12-31"], ["2025-12-31", "2026-02-01"])
        self.check_sort(1, ["ü", "u", "z", "ş", "s", "ö", "o", "i", "ı", "ğ", "g", "ç", "c", ""],
                        ["c", "ç", "g", "ğ", "ı", "i", "o", "ö", "s", "ş", "u", "ü", "z"])
        self.check_sort(1, ["İz", "Irmak", "hata"], ["hata", "Irmak", "İz"])

    def test_sort_checkbox_and_title(self):
        found = rows(4, "1", "", "1")
        self.assertEqual(ids(database(sort=(4, False)).visible_rows(found)), [1, 0, 2])
        self.assertEqual(ids(database(sort=(4, True)).visible_rows(found)), [0, 2, 1])
        found = [Row(1, "", {}), Row(2, "b", {}), Row(3, "a", {})]
        self.assertEqual(ids(database(sort=(TITLE, False)).visible_rows(found)), [3, 2, 1])

    def check_filter(self, property_id, values, operator, wanted, expected):
        found = database(filter=(property_id, operator, wanted)).visible_rows(rows(property_id, *values))
        self.assertEqual(ids(found), expected, (operator, wanted))

    def test_filters(self):
        words = ["IŞIK", "ışık", "İşik", "kara", ""]
        self.check_filter(1, words, "contains", "işi", [0, 1, 2])
        self.check_filter(1, words, "is", "KARA", [3])
        self.check_filter(1, words, "is empty", "", [4])
        self.check_filter(1, words, "is not empty", "", [0, 1, 2, 3])
        numbers = ["9", "10", "", "10.0"]
        self.check_filter(2, numbers, "<", "10", [0])
        self.check_filter(2, numbers, ">", "9", [1, 3])
        self.check_filter(2, numbers, "is", "10", [1, 3])
        dates = ["2026-01-01", "2026-12-31", ""]
        self.check_filter(3, dates, "<", "2026-06-01", [0])
        self.check_filter(3, dates, ">", "2026-06-01", [1])
        self.check_filter(3, dates, "contains", "31 ara", [1])
        self.check_filter(4, ["1", ""], "is", "1", [0])
        self.check_filter(4, ["1", ""], "is", "", [1])
        self.check_filter(5, ["Açık", "Eski"], "is", "Açık", [0])

    def test_filter_title_and_deleted_property(self):
        found = [Row(1, "Elma", {}), Row(2, "armut", {})]
        self.assertEqual(ids(database(filter=(TITLE, "contains", "EL")).visible_rows(found)), [1])
        lost = database(filter=(99, "is", "x"), sort=(99, True))
        self.assertEqual(ids(lost.visible_rows(found)), [1, 2])
        self.assertEqual(database().visible_rows([]), [])

    def test_groups(self):
        found = rows(5, "Kapalı", "", "Silinmiş", "Açık")
        groups = database(group=5).groups(found)
        self.assertEqual([(option, ids(r)) for option, r in groups], [("Açık", [3]), ("Kapalı", [0]), ("", [1, 2])])
        self.assertEqual(database().groups([]), [("Açık", []), ("Kapalı", []), ("", [])])
        self.assertEqual(Database([TEXT]).groups(found), [("", found)])
        self.assertIsNone(Database([TEXT], group=1).group_property())

    def test_json_and_new(self):
        made = database(view="board", filter=(1, "is", "ç"), sort=(2, True), group=5)
        self.assertEqual(Database.from_json(made.to_json()), made)
        new = Database.new()
        self.assertEqual([(p.name, p.type, p.options) for p in new.properties],
                         [("Durum", "select", ["Yapılacak", "Sürüyor", "Bitti"]), ("Tarih", "date", [])])
        self.assertEqual((new.view, new.group), ("table", 1))
        self.assertEqual(new.add_property("x", "text").id, 3)
        self.assertEqual(Database([]).add_property("x", "text").id, 1)


class StoreTest(unittest.TestCase):
    def test_row_moved_to_other_database(self):
        other = Database([Property(1, "Fiyat", "number")], sort=(1, False))
        self.store.save(5, other)
        self.store.set_value(1, 2, 1, "Bitti")
        self.db.execute("UPDATE page SET parent_id = 5 WHERE id = 2")
        self.assertEqual([row.values for row in other.visible_rows(self.store.rows(5))], [{}, {}])
        self.store.set_value(5, 2, 1, "7")
        self.db.execute("UPDATE page SET parent_id = 1 WHERE id = 2")
        self.assertEqual(self.store.rows(1)[1].values, {1: "Bitti"})    # geri taşınınca değeri durur

    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        self.db.execute("PRAGMA foreign_keys = ON")
        self.db.execute(PAGE)
        self.store = DatabaseStore(self.db)
        DatabaseStore(self.db)    # tablolar varken tekrar açmak sorun olmamalı
        self.page(1, None)
        self.page(2, 1, pos=1)
        self.page(3, 1, pos=0)
        self.page(4, 1, deleted=1)
        self.page(5, None)
        self.page(6, 5)
        self.database = Database.new()
        self.store.save(1, self.database)

    def page(self, id, parent, pos=0, deleted=0):
        self.db.execute("INSERT INTO page (id, parent_id, title, pos, deleted) VALUES (?, ?, ?, ?, ?)",
                        (id, parent, f"s{id}", pos, deleted))

    def values(self):
        return self.db.execute("SELECT page_id, property_id, value FROM value ORDER BY 1, 2").fetchall()

    def test_load_save(self):
        self.assertIsNone(self.store.load(5))
        self.assertEqual(self.store.load(1), self.database)
        self.database.view = "list"
        self.store.save(1, self.database)
        self.assertEqual(self.store.load(1).view, "list")

    def test_rows_and_values(self):
        self.store.set_value(1, 2, 1, "Bitti")
        self.store.set_value(1, 2, 2, "2026-01-01")
        self.assertEqual(self.store.rows(1), [Row(3, "s3", {}), Row(2, "s2", {1: "Bitti", 2: "2026-01-01"})])
        self.store.set_value(1, 2, 1, "Sürüyor")
        self.store.set_value(1, 2, 2, "")
        self.assertEqual(self.values(), [(2, 1, "Sürüyor")])
        self.assertEqual(self.store.rows(2), [])

    def test_remove_property(self):
        self.store.set_value(1, 2, 1, "Bitti")
        self.store.set_value(5, 6, 1, "başka veritabanı")
        self.database.filter, self.database.sort = (1, "is", "Bitti"), (1, False)
        self.store.remove_property(1, self.database, 1)
        loaded = self.store.load(1)
        self.assertEqual(loaded, self.database)
        self.assertEqual((loaded.filter, loaded.sort, loaded.group, len(loaded.properties)), (None, None, None, 1))
        self.assertEqual(self.values(), [(6, 1, "başka veritabanı")])

    def test_rename_option(self):
        self.store.set_value(1, 2, 1, "Bitti")
        self.store.set_value(1, 3, 1, "Sürüyor")
        self.store.set_value(5, 6, 1, "Bitti")
        self.database.filter = (1, "is", "Bitti")
        self.store.rename_option(1, self.database, 1, "Bitti", "Tamam")
        self.assertEqual(self.store.load(1).property(1).options, ["Yapılacak", "Sürüyor", "Tamam"])
        self.assertEqual(self.store.load(1).filter, (1, "is", "Tamam"))
        self.assertEqual(self.values(), [(2, 1, "Tamam"), (3, 1, "Sürüyor"), (6, 1, "Bitti")])
        self.store.rename_option(1, self.database, 1, "Tamam", "Sürüyor")    # birleşir
        self.assertEqual(self.database.property(1).options, ["Yapılacak", "Sürüyor"])

    def test_failed_write_changes_nothing(self):
        self.store.set_value(1, 2, 1, "Bitti")
        self.db.execute("CREATE TRIGGER stop BEFORE INSERT ON database BEGIN SELECT RAISE(ABORT, 'x'); END")
        with self.assertRaises(sqlite3.Error):
            self.store.remove_property(1, self.store.load(1), 1)
        with self.assertRaises(sqlite3.Error):
            self.store.rename_option(1, self.store.load(1), 1, "Bitti", "Tamam")
        self.assertEqual(self.values(), [(2, 1, "Bitti")])

    def test_remove_and_cascade(self):
        self.store.set_value(1, 2, 1, "Bitti")
        self.store.set_value(5, 6, 1, "kalır")
        self.store.remove(1)
        self.assertIsNone(self.store.load(1))
        self.assertEqual(self.values(), [(6, 1, "kalır")])
        self.assertEqual(len(self.store.rows(1)), 2)
        self.store.save(5, Database.new())
        self.db.execute("DELETE FROM page WHERE id = 5")
        self.assertEqual(self.values(), [])
        self.assertIsNone(self.store.load(5))


if __name__ == "__main__":
    unittest.main()
