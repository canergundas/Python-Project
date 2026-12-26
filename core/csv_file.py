"""Converts a database to CSV text and back. Knows nothing about the interface."""

import csv
import io
import re

from core.database import Database, Property, Row, parse_value, show_value

CHECKED, UNCHECKED = "Yes", "No"
THOUSANDS = r"[+-]?\d{1,3}(\.\d{3})*(,\d+)?"  # Turkish number format


def to_csv(database: Database, rows: list[Row]) -> str:
    """The first column holds the row names.

    Save the file as "utf-8-sig" so that Excel recognizes Turkish letters.
    """
    output = io.StringIO()
    writer = csv.writer(output, lineterminator="\n")
    writer.writerow(["Name"] + [prop.name for prop in database.properties])
    for row in rows:
        writer.writerow(
            [row.title] + [to_cell(prop, row.value(prop.id)) for prop in database.properties]
        )
    return output.getvalue()


def to_cell(prop: Property, stored: str) -> str:
    if prop.type == "checkbox":
        return CHECKED if stored else UNCHECKED
    return show_value(prop, stored)


def from_csv(text: str) -> tuple[Database, list[tuple[str, dict[int, str]]]]:
    """Returns (Database, rows).

    The rows are for DatabaseStore.add_rows. ValueError if the file is empty.
    """
    text = text.removeprefix("\ufeff")  # the mark Excel puts at the start of the file
    header = text.split("\n")[0]
    delimiter = ";" if header.count(";") > header.count(",") else ","  # Turkish Excel uses ;
    try:
        lines = [line for line in csv.reader(io.StringIO(text), delimiter=delimiter) if any(line)]
    except csv.Error as error:  # for example an unclosed quote
        raise ValueError(f"The file is damaged: {error}") from error
    if not lines:
        raise ValueError("The file has no rows.")
    width = max(len(line) for line in lines)
    # Short rows are filled up with empty cells
    names, *lines = [line + [""] * (width - len(line)) for line in lines]
    properties, columns = [], []
    for i in range(1, width):
        cells = [line[i].strip() for line in lines]
        if delimiter == ";" and all(re.fullmatch(THOUSANDS, cell) for cell in cells if cell):
            # "1.500" is one thousand five hundred
            cells = [cell.replace(".", "") for cell in cells]
        prop, values = read_column(i, names[i].strip() or f"Column {i}", cells)
        properties.append(prop)
        columns.append(values)
    rows = [
        (line[0].strip(), {p.id: values[n] for p, values in zip(properties, columns)})
        for n, line in enumerate(lines)
    ]
    return Database(properties), rows


def read_column(property_id: int, name: str, cells: list[str]) -> tuple[Property, list[str]]:
    """Finds a column's type from its cells.

    It is checkbox, number or date if every cell fits, otherwise text.
    """
    filled = {cell.strip() for cell in cells} - {""}
    if filled and filled <= {CHECKED, UNCHECKED}:
        return Property(property_id, name, "checkbox"), [
            "1" if cell.strip() == CHECKED else "" for cell in cells
        ]
    for property_type in ("number", "date") if filled else ():
        prop = Property(property_id, name, property_type)
        try:
            return prop, [parse_value(prop, cell) for cell in cells]
        except ValueError:  # not this type, try the next one
            continue
    return Property(property_id, name), [cell.strip() for cell in cells]
