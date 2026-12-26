"""Converts a database to CSV text and back. Knows nothing about the interface."""
import csv
import io
import re

from core.database import Database, Property, parse_value, show_value

CHECKED, UNCHECKED = "Yes", "No"
THOUSANDS = r"[+-]?\d{1,3}(\.\d{3})*(,\d+)?"    # Turkish number format


def to_csv(database, rows):
    """The first column holds the row names. Save the file as "utf-8-sig" so that Excel recognizes Turkish letters."""
    output = io.StringIO()
    writer = csv.writer(output, lineterminator="\n")
    writer.writerow(["Name"] + [property.name for property in database.properties])
    for row in rows:
        writer.writerow([row.title] + [to_cell(property, row.value(property.id)) for property in database.properties])
    return output.getvalue()


def to_cell(property, stored):
    if property.type == "checkbox":
        return CHECKED if stored else UNCHECKED
    return show_value(property, stored)


def from_csv(text):
    """Returns (Database, rows); the rows are for DatabaseStore.add_rows. ValueError if the file is empty."""
    text = text.removeprefix("\ufeff")    # the mark Excel puts at the start of the file
    header = text.split("\n")[0]
    delimiter = ";" if header.count(";") > header.count(",") else ","    # Turkish Excel uses ;
    try:
        lines = [line for line in csv.reader(io.StringIO(text), delimiter=delimiter) if any(line)]
    except csv.Error as error:    # for example an unclosed quote
        raise ValueError(f"The file is damaged: {error}")
    if not lines:
        raise ValueError("The file has no rows.")
    width = max(len(line) for line in lines)
    names, *lines = [line + [""] * (width - len(line)) for line in lines]    # short rows are filled up with empty cells
    properties, columns = [], []
    for i in range(1, width):
        cells = [line[i].strip() for line in lines]
        if delimiter == ";" and all(re.fullmatch(THOUSANDS, cell) for cell in cells if cell):
            cells = [cell.replace(".", "") for cell in cells]    # "1.500" is one thousand five hundred
        property, values = read_column(i, names[i].strip() or f"Column {i}", cells)
        properties.append(property)
        columns.append(values)
    rows = [(line[0].strip(), {p.id: values[n] for p, values in zip(properties, columns)}) for n, line in enumerate(lines)]
    return Database(properties), rows


def read_column(id, name, cells):
    """Finds a column's type from its cells: checkbox, number or date if every cell fits, otherwise text."""
    filled = {cell.strip() for cell in cells} - {""}
    if filled and filled <= {CHECKED, UNCHECKED}:
        return Property(id, name, "checkbox"), ["1" if cell.strip() == CHECKED else "" for cell in cells]
    for type in ("number", "date") if filled else ():
        property = Property(id, name, type)
        try:
            return property, [parse_value(property, cell) for cell in cells]
        except ValueError:
            pass
    return Property(id, name), [cell.strip() for cell in cells]
