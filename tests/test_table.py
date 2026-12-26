import unittest

from core.document import Block, Document
from core.table import (
    NEW,
    cells,
    insert_column,
    insert_row,
    remove_column,
    remove_row,
    set_cell,
    to_text,
)


class TableTest(unittest.TestCase):
    def test_cells(self):
        self.assertEqual(cells(NEW), [["", ""]] * 3)
        self.assertEqual(cells(""), [[""]])
        self.assertEqual(cells("a\tb\nc"), [["a", "b"], ["c", ""]])
        self.assertEqual(to_text(cells("a\tb\nc\t")), "a\tb\nc\t")

    def test_cell_cannot_break_table(self):
        text = set_cell("a\tb", 0, 1, "x\ty\nz")
        self.assertEqual(cells(text), [["a", "x y z"]])
        # Spaces are not removed while typing
        self.assertEqual(set_cell("a", 0, 0, "two  spaces "), "two  spaces ")

    def test_rows_and_columns(self):
        text = "a\tb\nc\td"
        self.assertEqual(cells(insert_row(text, 1)), [["a", "b"], ["", ""], ["c", "d"]])
        self.assertEqual(cells(insert_column(text, 2)), [["a", "b", ""], ["c", "d", ""]])
        self.assertEqual(remove_row(text, 0), "c\td")
        self.assertEqual(remove_column(text, 0), "b\nd")
        self.assertEqual((remove_row("a\tb", 0), remove_column("a\nb", 0)), ("a\tb", "a\nb"))

    def test_in_document(self):
        """The table is selected and deleted as a whole; a cell change is undone."""
        document = Document([Block(text="top"), Block("table", NEW), Block(text="sub")])
        document.set_text(1, set_cell(NEW, 0, 0, "x"))
        document.undo()
        self.assertEqual(document.blocks[1].text, NEW)
        self.assertEqual(document.merge_up(2), (1, 0))
        self.assertEqual([b.text for b in document.blocks], ["top", "sub"])


if __name__ == "__main__":
    unittest.main()
