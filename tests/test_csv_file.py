import unittest

from core.csv_file import from_csv, to_csv
from core.database import Database, Property, Row


class CsvTest(unittest.TestCase):
    def test_roundtrip(self):
        database = Database([Property(1, "Not"), Property(2, "Puan", "number"), Property(3, "Gün", "date"),
                             Property(4, "Tamam", "checkbox")])
        rows = [Row(1, "Ödev, \"zor\"", {1: "iki\nsatır", 2: "3.5", 3: "2027-01-05", 4: "1"}), Row(2, "Boş", {})]
        text = to_csv(database, rows)
        self.assertEqual(text.split("\n")[0], "Ad,Not,Puan,Gün,Tamam")
        self.assertIn("3,5", text)
        read, found = from_csv(text)
        self.assertEqual(read, database)
        self.assertEqual(found, [(rows[0].title, rows[0].values), ("Boş", {1: "", 2: "", 3: "", 4: ""})])

    def test_select_is_written_as_text(self):
        tags = Property(1, "Etiket", "multi_select", ["Ev", "Okul"])
        self.assertEqual(to_csv(Database([tags]), [Row(1, "a", {1: "Ev\nOkul"})]), 'Ad,Etiket\na,"Ev, Okul"\n')

    def test_excel_file(self):
        """Türkçe Excel: başta işaret, ayraç noktalı virgül, satır sonu \\r\\n."""
        database, rows = from_csv("\ufeffAd;Fiyat;\r\nElma;3,5;x\r\n\r\nArmut\r\n")
        self.assertEqual([(p.id, p.name, p.type) for p in database.properties], [(1, "Fiyat", "number"), (2, "Sütun 2", "text")])
        self.assertEqual(rows, [("Elma", {1: "3.5", 2: "x"}), ("Armut", {1: "", 2: ""})])

    def test_turkish_thousands(self):
        self.assertEqual([row[1][1] for row in from_csv("Ad;Tutar\na;1.500\nb;12.000,50\nc;7")[1]], ["1500", "12000.50", "7"])
        self.assertEqual(from_csv("Ad,Oran\na,1.500")[1][0][1], {1: "1.500"})

    def test_broken_file(self):
        with self.assertRaises(ValueError):
            from_csv('Ad,Not\na,"' + "x" * 200000)

    def test_mixed_and_empty_columns_are_text(self):
        database, rows = from_csv("Ad,Karışık,Boş\na,5,\nb,beş,\n")
        self.assertEqual([p.type for p in database.properties], ["text", "text"])
        self.assertEqual(rows[0], ("a", {1: "5", 2: ""}))

    def test_only_header_and_empty_file(self):
        self.assertEqual(from_csv("Ad,Not\n")[1], [])
        for text in ("", "\n\n", "\ufeff"):
            with self.assertRaises(ValueError):
                from_csv(text)


if __name__ == "__main__":
    unittest.main()
