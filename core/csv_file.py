"""Veritabanını CSV metnine, CSV metnini veritabanına çevirir. Arayüzü bilmez."""
import csv
import io
import re

from core.database import Database, Property, parse_value, show_value

CHECKED, UNCHECKED = "Evet", "Hayır"
THOUSANDS = r"[+-]?\d{1,3}(\.\d{3})*(,\d+)?"    # Türkçe sayı yazımı


def to_csv(database, rows):
    """İlk sütun satırların adıdır. Excel Türkçe harfleri tanısın diye dosyayı "utf-8-sig" ile kaydedin."""
    output = io.StringIO()
    writer = csv.writer(output, lineterminator="\n")
    writer.writerow(["Ad"] + [property.name for property in database.properties])
    for row in rows:
        writer.writerow([row.title] + [to_cell(property, row.value(property.id)) for property in database.properties])
    return output.getvalue()


def to_cell(property, stored):
    if property.type == "checkbox":
        return CHECKED if stored else UNCHECKED
    return show_value(property, stored)


def from_csv(text):
    """(Database, satırlar) döndürür; satırlar DatabaseStore.add_rows içindir. Dosya boşsa ValueError."""
    text = text.removeprefix("\ufeff")    # Excel'in dosya başına koyduğu işaret
    header = text.split("\n")[0]
    delimiter = ";" if header.count(";") > header.count(",") else ","    # Türkçe Excel ; kullanır
    try:
        lines = [line for line in csv.reader(io.StringIO(text), delimiter=delimiter) if any(line)]
    except csv.Error as error:    # örneğin kapanmayan tırnak
        raise ValueError(f"Dosya bozuk: {error}")
    if not lines:
        raise ValueError("Dosyada satır yok.")
    width = max(len(line) for line in lines)
    names, *lines = [line + [""] * (width - len(line)) for line in lines]    # kısa satırlar boş hücreyle uzar
    properties, columns = [], []
    for i in range(1, width):
        cells = [line[i].strip() for line in lines]
        if delimiter == ";" and all(re.fullmatch(THOUSANDS, cell) for cell in cells if cell):
            cells = [cell.replace(".", "") for cell in cells]    # "1.500" bin beş yüzdür
        property, values = read_column(i, names[i].strip() or f"Sütun {i}", cells)
        properties.append(property)
        columns.append(values)
    rows = [(line[0].strip(), {p.id: values[n] for p, values in zip(properties, columns)}) for n, line in enumerate(lines)]
    return Database(properties), rows


def read_column(id, name, cells):
    """Sütunun türünü içindekilerden bulur: bütün hücreler uyuyorsa kutu, sayı ya da tarih; uymuyorsa yazı."""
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
