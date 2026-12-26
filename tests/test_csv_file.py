import unittest

from core.csv_file import from_csv, to_csv
from core.database import Database, Property, Row


class CsvTest(unittest.TestCase):
    def test_roundtrip(self):
        database = Database(
            [
                Property(1, "Note"),
                Property(2, "Points", "number"),
                Property(3, "Day", "date"),
                Property(4, "OK", "checkbox"),
            ]
        )
        rows = [
            Row(1, 'Homework, "hard"', {1: "two\nlines", 2: "3.5", 3: "2027-01-05", 4: "1"}),
            Row(2, "Empty", {}),
        ]
        text = to_csv(database, rows)
        self.assertEqual(text.split("\n")[0], "Name,Note,Points,Day,OK")
        self.assertIn("3.5", text)
        read, found = from_csv(text)
        self.assertEqual(read, database)
        self.assertEqual(
            found, [(rows[0].title, rows[0].values), ("Empty", {1: "", 2: "", 3: "", 4: ""})]
        )

    def test_select_is_written_as_text(self):
        tags = Property(1, "Tags", "multi_select", ["Home", "School"])
        self.assertEqual(
            to_csv(Database([tags]), [Row(1, "a", {1: "Home\nSchool"})]),
            'Name,Tags\na,"Home, School"\n',
        )

    def test_excel_file(self):
        """Turkish Excel: a mark at the start, semicolons between cells, \\r\\n at line ends."""
        database, rows = from_csv("\ufeffName;Price;\r\nApple;3,5;x\r\n\r\nPear\r\n")
        self.assertEqual(
            [(p.id, p.name, p.type) for p in database.properties],
            [(1, "Price", "number"), (2, "Column 2", "text")],
        )
        self.assertEqual(rows, [("Apple", {1: "3.5", 2: "x"}), ("Pear", {1: "", 2: ""})])

    def test_turkish_thousands(self):
        self.assertEqual(
            [row[1][1] for row in from_csv("Name;Total\na;1.500\nb;12.000,50\nc;7")[1]],
            ["1500", "12000.50", "7"],
        )
        self.assertEqual(from_csv("Name,Ratio\na,1.500")[1][0][1], {1: "1.500"})

    def test_broken_file(self):
        with self.assertRaises(ValueError):
            from_csv('Name,Note\na,"' + "x" * 200000)

    def test_mixed_and_empty_columns_are_text(self):
        database, rows = from_csv("Name,Mixed,Empty\na,5,\nb,five,\n")
        self.assertEqual([p.type for p in database.properties], ["text", "text"])
        self.assertEqual(rows[0], ("a", {1: "5", 2: ""}))

    def test_only_header_and_empty_file(self):
        self.assertEqual(from_csv("Name,Note\n")[1], [])
        for text in ("", "\n\n", "\ufeff"):
            with self.assertRaises(ValueError):
                from_csv(text)


if __name__ == "__main__":
    unittest.main()
