"""Tests the database model and its storage with an in-memory sqlite."""

import sqlite3
import unittest

from core.database import TITLE, Database, DatabaseStore, Property, Row, parse_value, show_value
from core.document import Block
from core.store import Store

PAGE = (
    "CREATE TABLE page (id INTEGER PRIMARY KEY, parent_id INTEGER REFERENCES page(id) "
    "ON DELETE CASCADE, title TEXT NOT NULL DEFAULT '', pos INTEGER NOT NULL DEFAULT 0, "
    "status TEXT, deleted INTEGER NOT NULL DEFAULT 0)"
)

TEXT = Property(1, "Note")
NUMBER = Property(2, "Number", "number")
DATE = Property(3, "Date", "date")
CHECK = Property(4, "OK", "checkbox")
SELECT = Property(5, "Status", "select", ["Open", "Closed"])
MULTI = Property(6, "Tags", "multi_select", ["Home", "Home work", "School"])


def database(**settings):
    return Database([TEXT, NUMBER, DATE, CHECK, SELECT, MULTI], **settings)


def rows(property_id, *values):
    return [
        Row(i, str(i), {property_id: value} if value else {}) for i, value in enumerate(values)
    ]


def ids(found):
    return [row.id for row in found]


class ValueTest(unittest.TestCase):
    def test_parse(self):
        for prop, text, stored in (
            (TEXT, "  a  ", "a"),
            (NUMBER, "3,5", "3.5"),
            (NUMBER, "3.5", "3.5"),
            (NUMBER, "-10", "-10"),
            (NUMBER, " ", ""),
            (DATE, "31.12.2026", "2026-12-31"),
            (DATE, "2026-12-31", "2026-12-31"),
            (DATE, "5 January 2027", "2027-01-05"),
            (DATE, "31 DECEMBER 2026", "2026-12-31"),
            (DATE, "1 may 2026", "2026-05-01"),
            (DATE, "1.2.2026", "2026-02-01"),
            (DATE, "", ""),
            (CHECK, "1", "1"),
            (CHECK, "0", ""),
            (CHECK, "", ""),
            (SELECT, "Open", "Open"),
            (SELECT, "", ""),
            (MULTI, "School\nHome", "Home\nSchool"),
            (MULTI, "", ""),
        ):
            self.assertEqual(parse_value(prop, text), stored, (prop.type, text))

    def test_invalid(self):
        for prop, text in (
            (NUMBER, "abc"),
            (NUMBER, "nan"),
            (NUMBER, "1.2.3"),
            (DATE, "31.02.2026"),
            (DATE, "yesterday"),
            (CHECK, "yes"),
            (SELECT, "None"),
            (MULTI, "Home\nNone"),
        ):
            with self.assertRaises(ValueError, msg=text) as caught:
                parse_value(prop, text)
            self.assertTrue(str(caught.exception).endswith((".", "2026")))

    def test_show(self):
        self.assertEqual(show_value(DATE, "2026-12-31"), "31 December 2026")
        self.assertEqual(show_value(DATE, ""), "")
        self.assertEqual(show_value(NUMBER, "3.5"), "3.5")
        self.assertEqual((show_value(CHECK, "1"), show_value(CHECK, "")), ("✓", ""))
        self.assertEqual(show_value(TEXT, "a.b"), "a.b")
        self.assertEqual(show_value(MULTI, "Home\nSchool"), "Home, School")


class ViewTest(unittest.TestCase):
    def check_sort(self, property_id, values, ascending):
        found = rows(property_id, *values)
        for descending in (False, True):
            result = database(sorts=[(property_id, descending)]).visible_rows(found)
            filled = [row.values[property_id] for row in result if property_id in row.values]
            self.assertEqual(filled, ascending[::-1] if descending else ascending)
            self.assertEqual(
                [row.values for row in result[len(filled) :]],
                [{}] * (len(values) - len(ascending)),
            )

    def test_sort_types(self):
        self.check_sort(2, ["10", "", "9", "-1.5"], ["-1.5", "9", "10"])
        self.check_sort(3, ["2026-02-01", "", "2025-12-31"], ["2025-12-31", "2026-02-01"])
        self.check_sort(
            1,
            ["ü", "u", "z", "ş", "s", "ö", "o", "i", "ı", "ğ", "g", "ç", "c", ""],
            ["c", "ç", "g", "ğ", "ı", "i", "o", "ö", "s", "ş", "u", "ü", "z"],
        )
        self.check_sort(1, ["İz", "Irmak", "error"], ["error", "Irmak", "İz"])

    def test_sort_by_option_order(self):
        status = Property(1, "Status", "select", ["To do", "In progress", "Done"])
        found = rows(1, "Done", "Deleted", "", "To do", "In progress")
        self.assertEqual(
            ids(Database([status], sorts=[(1, False)]).visible_rows(found)), [3, 4, 0, 1, 2]
        )
        self.check_sort(
            6, ["School", "Home\nSchool", "", "Home"], ["Home", "Home\nSchool", "School"]
        )

    def test_sort_checkbox_and_title(self):
        found = rows(4, "1", "", "1")
        self.assertEqual(ids(database(sorts=[(4, False)]).visible_rows(found)), [1, 0, 2])
        self.assertEqual(ids(database(sorts=[(4, True)]).visible_rows(found)), [0, 2, 1])
        found = [Row(1, "", {}), Row(2, "b", {}), Row(3, "a", {})]
        self.assertEqual(ids(database(sorts=[(TITLE, False)]).visible_rows(found)), [3, 2, 1])

    def check_filter(self, property_id, values, operator, wanted, expected):
        found = database(filters=[(property_id, operator, wanted)]).visible_rows(
            rows(property_id, *values)
        )
        self.assertEqual(ids(found), expected, (operator, wanted))

    def test_filters(self):
        words = ["IŞIK", "ışık", "İşik", "dark", ""]
        self.check_filter(1, words, "contains", "işi", [0, 1, 2])
        self.check_filter(1, words, "is", "DARK", [3])
        self.check_filter(1, words, "is empty", "", [4])
        self.check_filter(1, words, "is not empty", "", [0, 1, 2, 3])
        numbers = ["9", "10", "", "10.0"]
        self.check_filter(2, numbers, "<", "10", [0])
        self.check_filter(2, numbers, ">", "9", [1, 3])
        self.check_filter(2, numbers, "is", "10", [1, 3])
        dates = ["2026-01-01", "2026-12-31", ""]
        self.check_filter(3, dates, "<", "2026-06-01", [0])
        self.check_filter(3, dates, ">", "2026-06-01", [1])
        self.check_filter(3, dates, "contains", "31 dec", [1])
        self.check_filter(4, ["1", ""], "is", "1", [0])
        self.check_filter(4, ["1", ""], "is", "", [1])
        self.check_filter(5, ["Open", "Old"], "is", "Open", [0])

    def test_opposite_and_multi_filters(self):
        self.check_filter(1, ["dark", "ok", ""], "is not", "ok", [0, 2])
        self.check_filter(1, ["dark", "ok", ""], "does not contain", "ar", [1, 2])
        tags = ["Home work", "Home\nSchool", ""]
        self.check_filter(6, tags, "contains", "Home", [1])  # "Home work" is a different option
        self.check_filter(6, tags, "does not contain", "Home", [0, 2])

    def test_many_filters_and_sorts(self):
        found = [
            Row(1, "b", {2: "1"}),
            Row(2, "a", {2: "2"}),
            Row(3, "a", {2: "1"}),
            Row(4, "c", {}),
            Row(5, "a", {2: "3"}),
        ]
        self.assertEqual(
            ids(database(sorts=[(2, True), (TITLE, False)]).visible_rows(found)), [5, 2, 3, 1, 4]
        )
        self.assertEqual(
            ids(database(sorts=[(TITLE, False), (2, True)]).visible_rows(found)), [5, 2, 3, 1, 4]
        )
        both = database(filters=[(TITLE, "is", "a"), (2, "<", "3"), (99, "is", "x")])
        self.assertEqual(ids(both.visible_rows(found)), [2, 3])

    def test_month(self):
        found = rows(3, "2027-02-01", "2027-02-28", "2027-02-01", "", "2027-03-01")
        weeks = database().month(found, 2027, 2)
        self.assertEqual([len(week) for week in weeks], [7] * 4)
        self.assertEqual((weeks[0][0][0].isoformat(), ids(weeks[0][0][1])), ("2027-02-01", [0, 2]))
        self.assertEqual((weeks[3][6][0].isoformat(), ids(weeks[3][6][1])), ("2027-02-28", [1]))
        march = database().month(found, 2027, 3)
        self.assertEqual(ids(march[0][0][1]), [4])
        other = Property(7, "Due", "date")
        self.assertEqual(Database([DATE, other], date=7).date_property(), other)
        self.assertEqual(Database([TEXT]).month(found, 2027, 2)[0][0][1], [])  # no date property

    def test_old_config(self):
        """An old record with a single filter and a single sort opens."""
        old = (
            '{"properties": [], "view": "list", "filter": [1, "is", "x"], '
            '"sort": null, "group": 1}'
        )
        self.assertEqual(Database.from_json(old), Database([], "list", [(1, "is", "x")], [], 1))

    def test_filter_title_and_deleted_property(self):
        found = [Row(1, "Apple", {}), Row(2, "pear", {})]
        self.assertEqual(
            ids(database(filters=[(TITLE, "contains", "AP")]).visible_rows(found)), [1]
        )
        lost = database(filters=[(99, "is", "x")], sorts=[(99, True)])
        self.assertEqual(ids(lost.visible_rows(found)), [1, 2])
        self.assertEqual(database().visible_rows([]), [])

    def test_groups(self):
        found = rows(5, "Closed", "", "Deleted", "Open")
        groups = database(group=5).groups(found)
        self.assertEqual(
            [(option, ids(r)) for option, r in groups],
            [("Open", [3]), ("Closed", [0]), ("", [1, 2])],
        )
        self.assertEqual(database().groups([]), [("Open", []), ("Closed", []), ("", [])])
        self.assertEqual(Database([TEXT]).groups(found), [("", found)])
        self.assertIsNone(Database([TEXT], group=1).group_property())

    def test_json_and_new(self):
        made = database(
            view="board",
            filters=[(1, "is", "ç"), (2, ">", "3")],
            sorts=[(2, True), (1, False)],
            group=5,
            date=3,
        )
        self.assertEqual(Database.from_json(made.to_json()), made)
        new = Database.new()
        self.assertEqual(
            [(p.name, p.type, p.options) for p in new.properties],
            [("Status", "select", ["To do", "In progress", "Done"]), ("Date", "date", [])],
        )
        self.assertEqual((new.view, new.group), ("table", 1))
        self.assertEqual(new.add_property("x", "text").id, 3)
        self.assertEqual(Database([]).add_property("x", "text").id, 1)


class StoreTest(unittest.TestCase):
    def test_row_moved_to_other_database(self):
        other = Database([Property(1, "Price", "number")], sorts=[(1, False)])
        self.store.save(5, other)
        self.store.set_value(1, 2, 1, "Done")
        self.db.execute("UPDATE page SET parent_id = 5 WHERE id = 2")
        self.assertEqual([row.values for row in other.visible_rows(self.store.rows(5))], [{}, {}])
        self.store.set_value(5, 2, 1, "7")
        self.db.execute("UPDATE page SET parent_id = 1 WHERE id = 2")
        # Its value is still there after moving back
        self.assertEqual(self.store.rows(1)[1].values, {1: "Done"})

    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        self.db.execute("PRAGMA foreign_keys = ON")
        self.db.execute(PAGE)
        self.store = DatabaseStore(self.db)
        DatabaseStore(self.db)  # opening again when the tables exist must not be a problem
        self.page(1, None)
        self.page(2, 1, pos=1)
        self.page(3, 1, pos=0)
        self.page(4, 1, deleted=1)
        self.page(5, None)
        self.page(6, 5)
        self.database = Database.new()
        self.store.save(1, self.database)

    def page(self, page_id, parent, pos=0, deleted=0):
        self.db.execute(
            "INSERT INTO page (id, parent_id, title, pos, deleted) VALUES (?, ?, ?, ?, ?)",
            (page_id, parent, f"s{page_id}", pos, deleted),
        )

    def values(self):
        return self.db.execute(
            "SELECT page_id, property_id, value FROM value ORDER BY 1, 2"
        ).fetchall()

    def test_load_save(self):
        self.assertIsNone(self.store.load(5))
        self.assertEqual(self.store.load(1), self.database)
        self.database.view = "list"
        self.store.save(1, self.database)
        self.assertEqual(self.store.load(1).view, "list")

    def test_rows_and_values(self):
        self.store.set_value(1, 2, 1, "Done")
        self.store.set_value(1, 2, 2, "2026-01-01")
        self.assertEqual(
            self.store.rows(1), [Row(3, "s3", {}), Row(2, "s2", {1: "Done", 2: "2026-01-01"})]
        )
        self.store.set_value(1, 2, 1, "In progress")
        self.store.set_value(1, 2, 2, "")
        self.assertEqual(self.values(), [(2, 1, "In progress")])
        self.assertEqual(self.store.rows(2), [])

    def test_remove_property(self):
        self.store.set_value(1, 2, 1, "Done")
        self.store.set_value(5, 6, 1, "another database")
        self.database.filters, self.database.sorts = [(1, "is", "Done")], [(1, False)]
        self.store.remove_property(1, self.database, 1)
        loaded = self.store.load(1)
        self.assertEqual(loaded, self.database)
        self.assertEqual(
            (loaded.filters, loaded.sorts, loaded.group, len(loaded.properties)), ([], [], None, 1)
        )
        self.assertEqual(self.values(), [(6, 1, "another database")])

    def test_rename_option(self):
        self.store.set_value(1, 2, 1, "Done")
        self.store.set_value(1, 3, 1, "In progress")
        self.store.set_value(5, 6, 1, "Done")
        self.database.filters = [(1, "is", "Done")]
        self.store.rename_option(1, self.database, 1, "Done", "OK")
        self.assertEqual(self.store.load(1).property(1).options, ["To do", "In progress", "OK"])
        self.assertEqual(self.store.load(1).filters, [(1, "is", "OK")])
        self.assertEqual(self.values(), [(2, 1, "OK"), (3, 1, "In progress"), (6, 1, "Done")])
        self.store.rename_option(1, self.database, 1, "OK", "In progress")  # they are merged
        self.assertEqual(self.database.property(1).options, ["To do", "In progress"])

    def test_failed_write_changes_nothing(self):
        self.store.set_value(1, 2, 1, "Done")
        self.db.execute(
            "CREATE TRIGGER stop BEFORE INSERT ON database BEGIN SELECT RAISE(ABORT, 'x'); END"
        )
        with self.assertRaises(sqlite3.Error):
            self.store.remove_property(1, self.store.load(1), 1)
        with self.assertRaises(sqlite3.Error):
            self.store.rename_option(1, self.store.load(1), 1, "Done", "OK")
        self.assertEqual(self.values(), [(2, 1, "Done")])

    def test_remove_and_cascade(self):
        self.store.set_value(1, 2, 1, "Done")
        self.store.set_value(5, 6, 1, "stays")
        self.store.remove(1)
        self.assertIsNone(self.store.load(1))
        self.assertEqual(self.values(), [(6, 1, "stays")])
        self.assertEqual(len(self.store.rows(1)), 2)
        self.store.save(5, Database.new())
        self.db.execute("DELETE FROM page WHERE id = 5")
        self.assertEqual(self.values(), [])
        self.assertIsNone(self.store.load(5))

    def test_rename_multi_option(self):
        tags = Property(3, "Tags", "multi_select", ["Home", "Home work", "School"])
        self.database.properties.append(tags)
        self.database.filters = [(3, "contains", "Home"), (1, "is", "Home")]
        self.store.set_value(1, 2, 3, "Home\nSchool")
        self.store.set_value(1, 3, 3, "Home work")
        # The two options are merged
        self.store.rename_option(1, self.database, 3, "Home", "School")
        values = {row.id: row.values.get(3) for row in self.store.rows(1)}
        self.assertEqual((values[2], values[3]), ("School", "Home work"))
        self.assertEqual(tags.options, ["School", "Home work"])
        self.assertEqual(
            self.store.load(1).filters, [(3, "contains", "School"), (1, "is", "Home")]
        )


class RealStoreTest(unittest.TestCase):
    """What needs the real page and block tables."""

    def setUp(self):
        self.pages = Store(":memory:")
        self.addCleanup(self.pages.close)
        self.store = DatabaseStore(self.pages.db)
        self.page = self.pages.add_page(None, "List")
        self.store.save(self.page, database())

    def test_add_rows(self):
        first = self.pages.add_page(self.page, "first")
        self.store.add_rows(self.page, [("a", {2: "5", 1: ""}), ("b", {})])
        found = self.store.rows(self.page)
        self.assertEqual(
            [(row.title, row.values) for row in found], [("first", {}), ("a", {2: "5"}), ("b", {})]
        )
        self.assertEqual(found[0].id, first)

    def test_add_rows_all_or_nothing(self):
        with self.assertRaises(sqlite3.IntegrityError):
            self.store.add_rows(self.page, [("a", {}), (None, {})])
        self.assertEqual(self.store.rows(self.page), [])

    def test_previews(self):
        a, b, gone = (self.pages.add_page(self.page, title) for title in "abc")
        self.pages.save_blocks(
            a, [Block("h1", "Start"), Block(), Block("page", "link"), Block(text="y" * 300)]
        )
        self.pages.save_blocks(gone, [Block(text="z")])
        self.pages.trash_page(gone)
        self.assertEqual(self.store.previews(self.page), {a: "Start\n" + "y" * 194})


if __name__ == "__main__":
    unittest.main()
