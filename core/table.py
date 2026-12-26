"""The simple table block.

The table is in the block's text: "\\n" separates rows, "\\t" separates cells.

That way saving, search and undo need nothing special for tables. The functions return the new
text; Document.set_text puts it in the block.
"""

NEW = "\t\n\t\n\t"  # 3 rows, 2 columns


def cells(text: str) -> list[list[str]]:
    """The cells; short rows are filled up with empty cells."""
    rows = [line.split("\t") for line in text.split("\n")]
    width = max(len(row) for row in rows)
    return [row + [""] * (width - len(row)) for row in rows]


def to_text(rows: list[list[str]]) -> str:
    return "\n".join(
        "\t".join(" ".join(cell.split()) if set(cell) & set("\t\n") else cell for cell in row)
        for row in rows
    )


def set_cell(text: str, row: int, column: int, value: str) -> str:
    rows = cells(text)
    rows[row][column] = value
    return to_text(rows)


def insert_row(text: str, row: int) -> str:
    """Opens an empty row at position row."""
    rows = cells(text)
    rows.insert(row, [""] * len(rows[0]))
    return to_text(rows)


def insert_column(text: str, column: int) -> str:
    return to_text([row[:column] + [""] + row[column:] for row in cells(text)])


def remove_row(text: str, row: int) -> str:
    """The last remaining row is not removed."""
    rows = cells(text)
    if len(rows) > 1:
        del rows[row]
    return to_text(rows)


def remove_column(text: str, column: int) -> str:
    """The last remaining column is not removed."""
    rows = cells(text)
    if len(rows[0]) > 1:
        rows = [row[:column] + row[column + 1 :] for row in rows]
    return to_text(rows)
